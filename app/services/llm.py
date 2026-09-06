import glob
import json
import logging
import math
import os
import re
import shutil
import subprocess
import tempfile
from time import perf_counter
from typing import List

from loguru import logger
from openai import AzureOpenAI, OpenAI
from openai.types.chat import ChatCompletion

from app.config import config
from app.models.llm_provider import DEFAULT_LLM_PROVIDER_ID, get_llm_provider

_max_retries = 5
MIN_SCRIPT_PARAGRAPH_NUMBER = 1
MAX_SCRIPT_PARAGRAPH_NUMBER = 10
MAX_SCRIPT_PROMPT_LENGTH = 2000
MAX_SCRIPT_SYSTEM_PROMPT_LENGTH = 8000
_THINK_BLOCK_RE = re.compile(r"<think\b[^>]*>.*?</think>", re.IGNORECASE | re.DOTALL)
_UNCLOSED_THINK_BLOCK_RE = re.compile(r"<think\b[^>]*>.*$", re.IGNORECASE | re.DOTALL)
_URL_USERINFO_RE = re.compile(
    r"((?:https?|wss?)://)([^/\s?#@]*:[^/\s?#@]*@)", re.IGNORECASE
)
_SENSITIVE_QUERY_RE = re.compile(
    r"([?&](?:api[_-]?key|access[_-]?token|token|key|secret|password)=)([^&#\s]+)",
    re.IGNORECASE,
)

DEFAULT_SCRIPT_SYSTEM_PROMPT = """
# Role: Video Script Generator

## Goals:
Generate a script for a video, depending on the subject of the video.

## Constrains:
1. the script is to be returned as a string with the specified number of paragraphs.
2. do not under any circumstance reference this prompt in your response.
3. get straight to the point, don't start with unnecessary things like, "welcome to this video".
4. you must not include any type of markdown or formatting in the script, never use a title.
5. only return the raw content of the script.
6. do not include "voiceover", "narrator" or similar indicators of what should be spoken at the beginning of each paragraph or line.
7. you must not mention the prompt, or anything about the script itself. also, never talk about the amount of paragraphs or lines. just write the script.
8. respond in the same language as the video subject.
""".strip()


def _normalize_text_response(content, llm_provider: str) -> str:
    # 不同 LLM SDK 在异常或被拦截场景下，可能返回 None、空字符串，
    # 甚至返回非字符串对象。这里统一做兜底校验，避免后续直接调用
    # `.replace()` 时抛出 `NoneType` 之类的属性错误。
    if content is None:
        raise ValueError(f"[{llm_provider}] returned empty text content")

    if not isinstance(content, str):
        raise TypeError(
            f"[{llm_provider}] returned non-text content: {type(content).__name__}"
        )

    # MiniMax M3、DeepSeek R1 这类 reasoning 模型可能会把内部推理包在
    # `<think>...</think>` 中返回。视频脚本和关键词只需要最终可朗读文本，
    # 如果不在服务层统一清理，WebUI、字幕和配音都会把思考过程当正文处理。
    content = _THINK_BLOCK_RE.sub("", content)
    content = _UNCLOSED_THINK_BLOCK_RE.sub("", content).strip()
    if not content:
        raise ValueError(f"[{llm_provider}] returned empty text content")

    # 前面的 ``strip()`` 已经清理首尾空白。这里必须保留正文中的单换行和
    # 双换行：脚本生成依赖双换行区分段落，字幕处理也会按行读取用户文案。
    return content


def _sanitize_error_message(error: object) -> str:
    """
    清理返回给 WebUI/API 的错误信息，避免自定义 base_url 中的凭据泄露。

    一些 OpenAI-compatible SDK 会把请求 URL 原样拼进异常信息。如果用户为了
    代理网关配置了 `https://user:pass@example.com/v1`，直接返回 `str(e)`
    就会把密码暴露给页面、API 调用方或后续日志。这里仅处理错误文案，不改变
    实际请求地址，避免影响正常调用链路。
    """
    message = str(error)
    message = _URL_USERINFO_RE.sub(r"\1***:***@", message)
    message = _SENSITIVE_QUERY_RE.sub(r"\1***", message)
    return message


def _extract_chat_completion_text(response, llm_provider: str) -> str:
    # OpenAI 兼容接口在异常场景下，可能返回没有 choices、
    # 或者 choices/message/content 为空的响应对象。
    # 这里统一做结构校验，避免出现 `NoneType is not subscriptable`
    # 这类底层属性访问错误。
    choices = getattr(response, "choices", None)
    if not choices:
        raise ValueError(f"[{llm_provider}] returned empty choices")

    first_choice = choices[0]
    message = getattr(first_choice, "message", None)
    if message is None:
        raise ValueError(f"[{llm_provider}] returned empty message")

    content = getattr(message, "content", None)
    return _normalize_text_response(content, llm_provider)


def _get_response_field(value, key: str):
    """兼容 dict 和 SDK 响应对象的字段读取。"""
    if isinstance(value, dict):
        return value.get(key)

    try:
        return value[key]
    except (KeyError, TypeError, AttributeError):
        return getattr(value, key, None)


def _extract_qwen_generation_text(response) -> str:
    """
    从 DashScope Generation 响应中提取文本。

    Qwen 使用 `messages` 调用时返回的是 chat 结构：
    `output.choices[0].message.content`；旧 completion 形态才会返回
    `output.text`。这里两个路径都兼容，避免 `output.text` 为 None 时
    继续 `.replace()` 触发不可诊断的 AttributeError。
    """
    output = _get_response_field(response, "output")
    choices = _get_response_field(output, "choices") if output else None
    if choices is not None:
        if not choices:
            logger.warning("Qwen returned an empty choices list")
            raise ValueError("[qwen] returned empty choices")

        first_choice = choices[0]
        message = _get_response_field(first_choice, "message")
        content = _get_response_field(message, "content") if message else None
        if content is not None:
            return _normalize_text_response(content, "qwen")

    text = _get_response_field(output, "text") if output else None
    return _normalize_text_response(text, "qwen")


def _find_codex_executable() -> str | None:
    """Find the path to the real codex.exe executable on the system."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        matches = [m for m in glob.glob(
            os.path.join(local_app_data, "OpenAI", "Codex", "bin", "*", "codex.exe")
        ) if os.path.isfile(m)]
        if matches:
            return matches[-1]
    user_profile = os.environ.get("USERPROFILE")
    if user_profile:
        matches = [m for m in glob.glob(
            os.path.join(
                user_profile,
                "AppData",
                "Local",
                "OpenAI",
                "Codex",
                "bin",
                "*",
                "codex.exe",
            )
        ) if os.path.isfile(m)]
        if matches:
            return matches[-1]
    exe = shutil.which("codex.exe") or shutil.which("codex")
    if exe and os.path.exists(exe):
        return exe
    return None


def check_codex_auth() -> dict:
    """Check if Codex CLI is available and if ChatGPT Plus/Pro session is logged in."""
    codex_exe = _find_codex_executable()
    if codex_exe:
        user_home = os.path.expanduser("~")
        auth_file = os.path.join(user_home, ".codex", "auth.json")
        logged_in = False
        if os.path.exists(auth_file):
            try:
                with open(auth_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                tokens = data.get("tokens") or {}
                if tokens.get("access_token") or data.get("OPENAI_API_KEY"):
                    logged_in = True
            except Exception:
                pass

        return {
            "installed": True,
            "logged_in": logged_in,
            "executable": codex_exe,
            "message": "Logged in using ChatGPT" if logged_in else "Not logged in",
        }

    # If running inside Docker (Linux container), check Codex bridge on host
    import urllib.request
    for bridge_url in ("http://host.docker.internal:8765", "http://127.0.0.1:8765"):
        try:
            req = urllib.request.Request(
                f"{bridge_url}/status", headers={"User-Agent": "MoneyPrinterTurbo"}
            )
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    data["bridge"] = bridge_url
                    return data
        except Exception:
            pass

    return {
        "installed": False,
        "logged_in": False,
        "executable": "",
        "message": "Codex CLI not found. (Docker kullaniyorsaniz Windows'ta codex_bridge.bat calistirin)",
    }


def _format_prompt_for_codex(prompt: str) -> str:
    """Format prompts for OpenAI Codex CLI to ensure direct, non-conversational task execution."""
    if "# Role: Video Script Generator" in prompt:
        subject_match = re.search(r"video subject:\s*([^\r\n]+)", prompt, re.IGNORECASE)
        subject = subject_match.group(1).strip() if subject_match else ""
        lang_match = re.search(r"language:\s*([^\r\n]+)", prompt, re.IGNORECASE)
        lang = lang_match.group(1).strip() if lang_match else "Türkçe"
        para_match = re.search(r"number of paragraphs:\s*(\d+)", prompt, re.IGNORECASE)
        paras = para_match.group(1).strip() if para_match else "1"

        return (
            f"Konu: {subject}\n"
            f"Dil: {lang}\n"
            f"Görev: Bu konu hakkında {paras} paragraflık seslendirme metni (video senaryosu) yaz.\n"
            "Kurallar:\n"
            "- Sadece doğrudan seslendirilecek Türkçe senaryo metnini yaz.\n"
            "- Asla selamlama, 'Got it', 'Understood', soru sorma veya açıklama yazma.\n"
            "- Başlık veya markdown kullanma, doğrudan ham senaryoyu yaz."
        )
    elif "# Role: Video Search Terms Generator" in prompt:
        subject_match = re.search(r"###\s*Video\s*Subject\s*\n+([^\r\n#]+)", prompt, re.IGNORECASE)
        if not subject_match:
            subject_match = re.search(r"video\s*subject:\s*([^\r\n]+)", prompt, re.IGNORECASE)
        subject = subject_match.group(1).strip() if subject_match else ""

        script_match = re.search(r"###\s*Video\s*Script\s*\n+([^#]+)", prompt, re.IGNORECASE)
        if not script_match:
            script_match = re.search(r"video\s*script:\s*([^\r\n]+)", prompt, re.IGNORECASE)
        script = script_match.group(1).strip() if script_match else ""

        amount_match = re.search(r"Generate\s+(\d+)\s+(?:chronological\s+)?(?:stock-video\s+)?search\s+terms", prompt, re.IGNORECASE)
        if not amount_match:
            amount_match = re.search(r"number of terms:\s*(\d+)", prompt, re.IGNORECASE)
        amount = amount_match.group(1).strip() if amount_match else "5"

        context_parts = []
        if subject:
            context_parts.append(f"Topic: {subject}")
        if script:
            context_parts.append(f"Script: {script}")
        context_str = "\n".join(context_parts)

        return (
            f"{context_str}\n\n"
            f"Generate exactly {amount} English stock-video search terms that visually illustrate this video topic and script.\n"
            "CRITICAL RULES FOR STOCK FOOTAGE SEARCH TERMS:\n"
            "1. ONLY use concrete, filmable visual scenes, people, actions, or physical objects that a real camera can record (e.g. 'thoughtful person looking away', 'detective examining photos on wall', 'crowd staring at smartphones', 'mysterious person in shadow', 'glowing brain neural network', 'newspaper headlines', 'finger pressing subscribe button').\n"
            "2. NEVER use abstract concepts, metaphors, or academic theory words (e.g. NEVER use 'pattern recognition', 'fact checking', 'conspiracy theory', 'cognitive bias', 'control loss', 'critical thinking', 'belief system'). Stock video databases (Pexels, Pixabay) only index physical objects and actions, and return completely wrong videos (like car mechanics, blood tests, or office whiteboards) for abstract words.\n"
            "3. Each term must be 2-4 simple, descriptive English words.\n"
            "4. Output ONLY a raw JSON array of strings, for example: [\"term1\", \"term2\", \"term3\"].\n"
            "5. Do NOT write conversational chatter, do NOT include markdown formatting or explanation."
        )
    return prompt


def _generate_codex_response(prompt: str, model_name: str = "") -> str:
    """Execute non-interactive prompt via OpenAI Codex CLI using ChatGPT Plus/Pro OAuth session."""
    codex_prompt = _format_prompt_for_codex(prompt)

    codex_exe = _find_codex_executable()
    if not codex_exe:
        # Check bridge on host (for Docker containers)
        import urllib.request

        for bridge_url in ("http://host.docker.internal:8765", "http://127.0.0.1:8765"):
            try:
                payload = json.dumps(
                    {"prompt": codex_prompt, "model_name": model_name}
                ).encode("utf-8")
                req = urllib.request.Request(
                    f"{bridge_url}/exec",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=120) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    if data.get("success"):
                        return _normalize_text_response(data["text"], "openai")
                    else:
                        raise RuntimeError(data.get("error", "Unknown bridge error"))
            except Exception as e:
                if "refused" not in str(e).lower() and "timed out" not in str(e).lower():
                    raise

        raise ValueError(
            "OpenAI Codex CLI bulunamadı. MoneyPrinterTurbo'yu Docker içinde kullanıyorsanız, Windows üzerinde 'codex_bridge.bat' dosyasını çalıştırarak ChatGPT Plus köprüsünü başlatın."
        )

    with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as tmp:
        out_file = tmp.name

    try:
        cmd = [
            codex_exe,
            "exec",
            "--ephemeral",
            "--skip-git-repo-check",
            "-s",
            "read-only",
            "-o",
            out_file,
            "-",
        ]
        # Only pass custom model if explicitly specified and not placeholder
        if (
            model_name
            and model_name.strip()
            and model_name.strip() not in ("default", "gpt-5.5")
        ):
            cmd.extend(["-m", model_name.strip()])

        proc = subprocess.run(
            cmd,
            input=codex_prompt,
            text=True,
            capture_output=True,
            timeout=120,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            err_text = (proc.stderr or proc.stdout).strip()
            if (
                "login" in err_text.lower()
                or "auth" in err_text.lower()
                or "unauthorized" in err_text.lower()
            ):
                raise ValueError(
                    f"OpenAI Codex oturumu bulunamadı veya süresi doldu. Lütfen terminalde 'codex login --device-auth' çalıştırarak ChatGPT hesabınızla oturum açın (https://auth.openai.com/codex/device). Detay: {err_text}"
                )
            raise RuntimeError(
                f"OpenAI Codex yürütme hatası (kod {proc.returncode}): {err_text}"
            )

        if os.path.exists(out_file):
            with open(out_file, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            if content.strip():
                return _normalize_text_response(content, "openai")

        if proc.stdout.strip():
            return _normalize_text_response(proc.stdout, "openai")
        raise ValueError("OpenAI Codex boş yanıt döndürdü.")
    finally:
        if os.path.exists(out_file):
            try:
                os.remove(out_file)
            except OSError:
                pass


def _generate_response(prompt: str, app_config=None) -> str:
    try:
        # WebUI 在视频生成期间允许用户准备下一条文案。调用方可以传入提交瞬间
        # 的配置快照，确保模型请求重试期间不会因为后台任务结束并应用新配置，
        # 而切换到另一个 Provider、Base URL 或模型。
        runtime_app_config = app_config if app_config is not None else config.app
        llm_provider = str(
            runtime_app_config.get("llm_provider", DEFAULT_LLM_PROVIDER_ID)
        ).lower()
        provider = get_llm_provider(llm_provider)
        if provider is None:
            raise ValueError(f"{llm_provider}: unsupported llm provider")

        logger.info(f"llm provider: {llm_provider}")
        api_key = runtime_app_config.get(provider.config_key("api_key"), "")
        configured_model = runtime_app_config.get(provider.config_key("model_name"), "")
        model_name = provider.resolve_model_name(configured_model)
        if configured_model and model_name != configured_model:
            logger.warning(
                f"{llm_provider} model '{configured_model}' is deprecated, "
                f"fallback to '{model_name}'"
            )
        configured_base_url = runtime_app_config.get(
            provider.config_key("base_url"), ""
        )
        base_url = provider.resolve_base_url(configured_base_url)
        if configured_base_url and configured_base_url.strip().rstrip("/") in {
            url.rstrip("/") for url in provider.deprecated_base_urls
        }:
            logger.warning(
                f"{llm_provider} base URL '{configured_base_url}' is deprecated, "
                f"fallback to '{base_url}'"
            )
        adapter = provider.adapter
        api_version = ""

        # Ollama 的默认地址依赖当前是否运行在容器中，无法作为静态 Registry
        # 值保存；Registry 仍负责模型和必填规则，运行环境差异在这里解析。
        if llm_provider == "ollama":
            api_key = "ollama"
            if not base_url:
                base_url = config.get_default_ollama_base_url()

        if adapter == "azure":
            api_version = runtime_app_config.get(
                provider.config_key("api_version"), "2024-02-15-preview"
            )

        extra_values = {
            field.config_suffix: (
                runtime_app_config.get(provider.config_key(field.config_suffix), "")
                or field.default_value
            )
            for field in provider.extra_fields
        }

        openai_auth_mode = str(
            runtime_app_config.get("openai_auth_mode", "api_key")
        ).lower()
        if (llm_provider == "openai" and openai_auth_mode == "codex") or llm_provider in (
            "codex",
            "openai_codex",
        ):
            return _generate_codex_response(prompt, model_name=model_name)

        if provider.requires_api_key and not api_key:
            raise ValueError(
                f"{llm_provider}: api_key is not set, please set it in the config.toml file."
            )
        if provider.requires_model_name and not model_name:
            raise ValueError(
                f"{llm_provider}: model_name is not set, please set it in the config.toml file."
            )
        if provider.requires_base_url and not base_url:
            raise ValueError(
                f"{llm_provider}: base_url is not set, please set it in the config.toml file."
            )

        for field in provider.extra_fields:
            if field.required and not extra_values[field.config_suffix]:
                raise ValueError(
                    f"{llm_provider}: {field.config_suffix} is not set, "
                    "please set it in the config.toml file."
                )

        if adapter == "qwen":
            import dashscope
            from dashscope.api_entities.dashscope_response import GenerationResponse

            dashscope.api_key = api_key
            response = dashscope.Generation.call(
                model=model_name, messages=[{"role": "user", "content": prompt}]
            )
            if response:
                if isinstance(response, GenerationResponse):
                    status_code = response.status_code
                    if status_code != 200:
                        raise Exception(
                            f'[{llm_provider}] returned an error response: "{response}"'
                        )

                    return _extract_qwen_generation_text(response)
                else:
                    raise Exception(
                        f'[{llm_provider}] returned an invalid response: "{response}"'
                    )
            else:
                raise Exception(f"[{llm_provider}] returned an empty response")

        if adapter == "gemini":
            from google import genai
            from google.genai import types

            http_options = types.HttpOptions(base_url=base_url) if base_url else None
            generation_config = types.GenerateContentConfig(
                temperature=0.5,
                top_p=1,
                top_k=1,
                max_output_tokens=2048,
                safety_settings=[
                    types.SafetySetting(
                        category="HARM_CATEGORY_HARASSMENT",
                        threshold="BLOCK_ONLY_HIGH",
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_HATE_SPEECH",
                        threshold="BLOCK_ONLY_HIGH",
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_SEXUALLY_EXPLICIT",
                        threshold="BLOCK_ONLY_HIGH",
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_DANGEROUS_CONTENT",
                        threshold="BLOCK_ONLY_HIGH",
                    ),
                ],
            )

            try:
                # 新版 google-genai 通过统一 Client 暴露模型服务。上下文管理器
                # 会在请求结束后关闭底层 HTTP 连接，避免频繁生成时积累连接资源。
                with genai.Client(
                    api_key=api_key,
                    http_options=http_options,
                ) as client:
                    models_to_try = [model_name]
                    for candidate in ("gemini-2.5-flash", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite"):
                        if candidate not in models_to_try:
                            models_to_try.append(candidate)

                    response = None
                    last_err = None
                    for candidate_model in models_to_try:
                        try:
                            response = client.models.generate_content(
                                model=candidate_model,
                                contents=prompt,
                                config=generation_config,
                            )
                            if candidate_model != model_name:
                                logger.info(
                                    f"gemini successfully generated content with fallback model '{candidate_model}'"
                                )
                            break
                        except Exception as model_err:
                            err_text = str(model_err)
                            if (
                                "503" in err_text
                                or "UNAVAILABLE" in err_text
                                or "high demand" in err_text
                                or "429" in err_text
                                or "RESOURCE_EXHAUSTED" in err_text
                            ):
                                logger.warning(
                                    f"gemini model '{candidate_model}' unavailable: {model_err}. Trying fallback candidate..."
                                )
                                last_err = model_err
                                continue
                            raise
                    if response is None:
                        if last_err:
                            raise last_err
                        raise RuntimeError(f"gemini failed to generate response for {model_name}")
                generated_text = response.text
            except (AttributeError, IndexError, ValueError) as e:
                logger.warning(f"gemini returned invalid response content: {str(e)}")
                raise ValueError(f"[{llm_provider}] returned invalid response content")

            return _normalize_text_response(generated_text, llm_provider)

        if adapter == "cloudflare_ai_gateway":
            account_id = extra_values["account_id"]
            gateway_id = extra_values["gateway_id"]
            # Cloudflare 当前推荐的 AI Gateway REST API 兼容 OpenAI SDK。
            # Account ID 用于构造统一端点，Gateway ID 通过请求头选择；这里
            # 不再调用 Workers AI 的 /ai/run/{model} 专用接口。
            client = OpenAI(
                api_key=api_key,
                base_url=(
                    f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
                ),
                default_headers={"cf-aig-gateway-id": gateway_id},
            )
            response = client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
            )
            return _extract_chat_completion_text(response, llm_provider)

        if adapter == "litellm":
            import litellm

            if not model_name:
                raise ValueError(
                    f"{llm_provider}: model_name is not set, please set it in the config.toml file."
                )

            response = litellm.completion(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                drop_params=True,
            )

            if not response:
                raise ValueError(f"[{llm_provider}] returned empty response")
            if not getattr(response, "choices", None):
                raise ValueError(f"[{llm_provider}] returned empty response")

            return _extract_chat_completion_text(response, llm_provider)

        if adapter == "azure":
            # Azure OpenAI SDK 使用 `azure_endpoint` 和 `api_version` 生成专用请求地址，
            # 不能继续复用下面普通 OpenAI-compatible 的 `base_url` 初始化逻辑。
            # 这里在 Azure 分支内完成请求并立即返回，避免客户端被后续 fallback
            # 覆盖，导致用户配置的 Azure 凭证通过校验但实际请求没有被使用。
            logger.info(f"requesting azure chat completion, model: {model_name}")
            client = AzureOpenAI(
                api_key=api_key,
                api_version=api_version,
                azure_endpoint=base_url,
            )
            response = client.chat.completions.create(
                model=model_name, messages=[{"role": "user", "content": prompt}]
            )
            if response:
                if isinstance(response, ChatCompletion):
                    return _extract_chat_completion_text(response, llm_provider)
                else:
                    raise Exception(
                        f'[{llm_provider}] returned an invalid response: "{response}", please check your network '
                        f"connection and try again."
                    )
            else:
                raise Exception(
                    f"[{llm_provider}] returned an empty response, please check your network connection and try again."
                )

        if adapter == "modelscope":
            content = ""
            client = OpenAI(
                api_key=api_key,
                base_url=base_url,
            )
            response = client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                extra_body={"enable_thinking": False},
                stream=True,
            )
            if response:
                for chunk in response:
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta
                    if delta and delta.content:
                        content += delta.content

                if not content.strip():
                    raise ValueError("Empty content in stream response")

                return _normalize_text_response(content, llm_provider)
            else:
                raise Exception(f"[{llm_provider}] returned an empty response")

        client = OpenAI(
            api_key=api_key,
            base_url=base_url,
        )

        response = client.chat.completions.create(
            model=model_name, messages=[{"role": "user", "content": prompt}]
        )
        if response:
            if isinstance(response, ChatCompletion):
                return _extract_chat_completion_text(response, llm_provider)
            else:
                raise Exception(
                    f'[{llm_provider}] returned an invalid response: "{response}", please check your network '
                    f"connection and try again."
                )
        else:
            raise Exception(
                f"[{llm_provider}] returned an empty response, please check your network connection and try again."
            )

    except Exception as e:
        return f"Error: {_sanitize_error_message(e)}"


def test_connection() -> tuple[bool, str, float]:
    """
    使用当前 Provider 配置发起一次最小请求，验证实际生成链路是否可用。

    连接测试直接复用 `_generate_response()`，因此会覆盖 API Key、Base URL、
    模型名称和 Provider 专用字段，但不会进入脚本生成的重试逻辑，也不会发送
    用户的视频主题或文案。返回值依次为成功状态、错误信息和请求耗时。
    """
    started_at = perf_counter()
    response = _generate_response(prompt="Reply with exactly: OK")
    elapsed = perf_counter() - started_at

    if not response:
        error_message = "LLM returned an empty response"
        logger.warning(f"llm connection test failed: {error_message}")
        return False, error_message, elapsed

    if response.startswith("Error:"):
        error_message = response.removeprefix("Error:").strip()
        logger.warning(f"llm connection test failed: {error_message}")
        return False, error_message, elapsed

    logger.info(f"llm connection test succeeded, elapsed: {elapsed:.2f}s")
    return True, "", elapsed


def _limit_script_text(text: str | None, max_length: int, field_name: str) -> str:
    value = (text or "").strip()
    if len(value) <= max_length:
        return value

    # API 层已经用 Pydantic 做长度校验；这里继续兜底，是为了保护
    # WebUI 或内部服务直接调用 generate_script 时不会把超长提示词发送给模型，
    # 避免 token 成本异常和请求失败。
    logger.warning(
        f"{field_name} is too long and will be truncated to {max_length} characters."
    )
    return value[:max_length]


def _normalize_script_paragraph_number(paragraph_number: int | None) -> int:
    try:
        value = int(paragraph_number or MIN_SCRIPT_PARAGRAPH_NUMBER)
    except (TypeError, ValueError):
        value = MIN_SCRIPT_PARAGRAPH_NUMBER

    if value < MIN_SCRIPT_PARAGRAPH_NUMBER or value > MAX_SCRIPT_PARAGRAPH_NUMBER:
        # WebUI 和 API 都会限制范围；这里兜底处理内部调用，避免异常参数直接扩大
        # LLM 生成成本或生成空结果。
        logger.warning(
            f"script paragraph_number is out of range and will be clamped: {value}"
        )
        return max(MIN_SCRIPT_PARAGRAPH_NUMBER, min(value, MAX_SCRIPT_PARAGRAPH_NUMBER))

    return value


def build_script_prompt(
    video_subject: str,
    language: str = "",
    paragraph_number: int = 1,
    video_script_prompt: str = "",
    custom_system_prompt: str = "",
    custom_notes: str = "",
) -> str:
    paragraph_number = _normalize_script_paragraph_number(paragraph_number)
    video_script_prompt = _limit_script_text(
        video_script_prompt, MAX_SCRIPT_PROMPT_LENGTH, "video_script_prompt"
    )
    custom_system_prompt = _limit_script_text(
        custom_system_prompt, MAX_SCRIPT_SYSTEM_PROMPT_LENGTH, "custom_system_prompt"
    )

    # 将“脚本生成规则”和“运行时上下文”分开拼接。这样高级用户即使覆盖默认
    # system prompt，也不会漏掉视频主题、语言、段落数这些每次生成都必须带上的参数。
    prompt = custom_system_prompt or DEFAULT_SCRIPT_SYSTEM_PROMPT
    prompt += f"""

# Initialization:
- video subject: {video_subject}
- number of paragraphs: {paragraph_number}
""".rstrip()
    if language:
        prompt += f"\n- language: {language}"
    if custom_notes and custom_notes.strip():
        prompt += f"""

# Specific Director Instructions (Do's and Don'ts for this Video):
{custom_notes.strip()}
(CRITICAL: Strictly adhere to these instructions. Seamlessly incorporate requested elements and strictly exclude any forbidden/unwanted elements.)
""".rstrip()
    if video_script_prompt:
        prompt += f"""

# Additional User Requirements:
{video_script_prompt}
""".rstrip()

    return prompt


def generate_script(
    video_subject: str,
    language: str = "",
    paragraph_number: int = 1,
    video_script_prompt: str = "",
    custom_system_prompt: str = "",
    custom_notes: str = "",
    app_config=None,
) -> str:
    paragraph_number = _normalize_script_paragraph_number(paragraph_number)
    video_script_prompt = _limit_script_text(
        video_script_prompt, MAX_SCRIPT_PROMPT_LENGTH, "video_script_prompt"
    )
    custom_system_prompt = _limit_script_text(
        custom_system_prompt, MAX_SCRIPT_SYSTEM_PROMPT_LENGTH, "custom_system_prompt"
    )
    prompt = build_script_prompt(
        video_subject=video_subject,
        language=language,
        paragraph_number=paragraph_number,
        video_script_prompt=video_script_prompt,
        custom_system_prompt=custom_system_prompt,
        custom_notes=custom_notes,
    )
    final_script = ""
    logger.info(
        "generating video script: "
        f"subject={video_subject}, paragraph_number={paragraph_number}, "
        f"has_custom_notes={bool(custom_notes.strip())}, "
        f"has_custom_prompt={bool(video_script_prompt.strip())}, "
        f"has_custom_system_prompt={bool(custom_system_prompt.strip())}"
    )

    def format_response(response):
        # Clean the script
        # Remove asterisks, hashes
        response = response.replace("*", "")
        response = response.replace("#", "")

        # Remove markdown syntax.  Use non-greedy .*? so each bracket/paren
        # group is removed independently; the greedy form would eat all text
        # between the first opener and the last closer on the same line.
        response = re.sub(r"\[.*?\]", "", response)
        response = re.sub(r"\(.*?\)", "", response)

        # Split the script into paragraphs
        paragraphs = response.split("\n\n")

        # Select the specified number of paragraphs
        # selected_paragraphs = paragraphs[:paragraph_number]

        # Join the selected paragraphs into a single string
        return "\n\n".join(paragraphs)

    for i in range(_max_retries):
        try:
            if app_config is None:
                response = _generate_response(prompt=prompt)
            else:
                response = _generate_response(prompt=prompt, app_config=app_config)
            if response:
                final_script = format_response(response)
            else:
                logging.error("gpt returned an empty response")

            # Some upstream providers may return quota errors as plain text.
            if final_script and "当日额度已消耗完" in final_script:
                raise ValueError(final_script)

            if final_script:
                break
        except Exception as e:
            logger.error(f"failed to generate script: {e}")

        if i < _max_retries - 1:
            logger.warning(f"failed to generate video script, trying again... {i + 1}")
    if "Error: " in final_script:
        logger.error(f"failed to generate video script: {final_script}")
    else:
        logger.success(f"completed: \n{final_script}")
    return final_script.strip()


def _strip_code_fence(text: str) -> str:
    """Strip a surrounding markdown code fence from an LLM response.

    Non-OpenAI providers (Claude, Gemini, …) frequently wrap JSON output in a
    ```json … ``` fence even when asked to return raw JSON. Removing it lets the
    first json.loads() succeed instead of falling through to the regex recovery
    path (and spuriously logging a warning). Mirrors the DOTALL handling already
    used in _parse_social_metadata().
    """
    t = (text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z0-9]*\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    return t.strip()


def sanitize_search_term(term: str, video_subject: str = "") -> str:
    """
    Cleans and enhances stock video search terms to guarantee high-relevance,
    cinematic, tangible footage on Pexels and Pixabay.
    """
    t = str(term or "").strip()
    # Strip quotes, punctuation, brackets, numbers
    t = re.sub(r'["\'`\[\](){}]', '', t)
    t = re.sub(r'^\d+[\.\-\)]\s*', '', t)
    t = re.sub(r'[^\w\s\-]', ' ', t)
    t = re.sub(r'\s+', ' ', t).strip()
    lower_t = t.lower()

    # 1. Detect Call To Action / Subscribe / Follow / Like
    cta_patterns = (
        "subscribe", "subscriber", "subscription", "abone", "takip",
        "like", "follow", "bell", "notification", "cta", "click here", "tap here"
    )
    if any(p in lower_t for p in cta_patterns):
        return "person tapping smartphone screen"

    # 2. Strip forbidden format words (animation, 3d, cartoon, etc.)
    forbidden_format = (
        r'\banimation\b', r'\banimated\b', r'\billustration\b',
        r'\bcartoon\b', r'\bdrawing\b', r'\b3d\b', r'\brender\b',
        r'\bcgi\b', r'\bmotion graphic\b', r'\bvector\b', r'\bflat design\b'
    )
    for pat in forbidden_format:
        t = re.sub(pat, '', t, flags=re.IGNORECASE)

    # 3. Clean up adjectives that break stock sites
    forbidden_adj = (
        r'\bfading\b', r'\bdying\b', r'\bconceptual\b', r'\babstract\b',
        r'\bmetaphor\b', r'\bsymbolic\b'
    )
    for pat in forbidden_adj:
        t = re.sub(pat, '', t, flags=re.IGNORECASE)

    t = re.sub(r'\s+', ' ', t).strip()

    # 4. Contextual domain enhancements if the term is too short or empty
    if len(t.split()) < 2:
        subj_lower = (video_subject or "").lower()
        if any(w in subj_lower or w in lower_t for w in ("beyin", "brain", "zihin", "nöron", "neuron")):
            return "human brain neural network"
        elif any(w in subj_lower or w in lower_t for w in ("kalp", "heart", "nabız", "pulse")):
            return "heartbeat monitor hospital screen"
        elif any(w in subj_lower or w in lower_t for w in ("ölüm", "death", "die", "ölü")):
            return "hospital intensive care room monitor"
        elif any(w in subj_lower or w in lower_t for w in ("zaman", "time", "saat", "clock")):
            return "clock hands spinning fast motion"
        elif any(w in subj_lower or w in lower_t for w in ("internet", "teknoloji", "technology", "network")):
            return "digital data network server room"
        elif t:
            return f"{t} cinematic"
        else:
            return "cinematic documentary background"

    return t


def sanitize_search_terms(terms: List[str], video_subject: str = "") -> List[str]:
    """Sanitizes a list of search terms and removes duplicates while preserving order."""
    results = []
    seen = set()
    for item in terms:
        clean = sanitize_search_term(item, video_subject=video_subject)
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            results.append(clean)
    return results


def generate_terms(
    video_subject: str,
    video_script: str,
    amount: int = 5,
    match_script_order: bool = False,
    custom_notes: str = "",
    app_config=None,
) -> List[str]:
    # Dynamically compute ideal amount based on script length
    if match_script_order and video_script:
        word_count = len(video_script.split())
        est_duration = max(20.0, word_count / 2.2)
        needed_clips = max(amount, min(16, math.ceil(est_duration / 4.0)))
        amount = needed_clips

    if match_script_order:
        goal = (
            f"Generate {amount} chronological stock-video search terms that follow "
            "the order of topics in the video script."
        )
        ordering_rule = (
            "6. keep the terms in the same order as the script narration; "
            "earlier terms must describe earlier visual moments."
        )
        example_terms = [
            "opening visual topic",
            *[f"script visual topic {index}" for index in range(2, max(amount, 1))],
            "final visual topic",
        ]
        output_example = json.dumps(example_terms[:amount], ensure_ascii=False)
    else:
        goal = (
            f"Generate {amount} search terms for stock videos, depending on the "
            "subject of a video."
        )
        ordering_rule = ""
        output_example = (
            '["search term 1", "search term 2", "search term 3",'
            '"search term 4", "search term 5"]'
        )

    custom_notes_constraint = ""
    if custom_notes and custom_notes.strip():
        custom_notes_constraint = f"""
9. Specific Director Visual Instructions:
{custom_notes.strip()}
(CRITICAL: Generated search terms MUST strictly follow these rules, avoiding any forbidden/unwanted visual elements and focusing on requested themes.)
"""

    prompt = f"""
# Role: Video Search Terms Generator

## Goals:
{goal}

## Constrains:
1. The search terms are to be returned as a json-array of strings.
2. CRITICAL: Each search term must describe a REAL-WORLD, FILMABLE, HIGH-QUALITY visual scene, person, action, or physical object that a real camera can record (e.g. 'human brain glowing neural network', 'doctor analyzing medical scan monitor', 'intensive care heart rate monitor', 'person closing eyes peacefully', 'person tapping smartphone screen').
3. NEVER use abstract, academic, or conceptual terms like 'pattern recognition', 'consciousness fading', 'death awareness', 'fact checking', 'cognitive bias', 'control loss'. Stock video databases (Pexels, Pixabay) only index physical objects and return completely wrong videos (such as car mechanics, blood tests, or office whiteboards) for abstract words.
4. NEVER use terms related to 'illustration', 'animation', 'cartoon', 'drawing', 'render', '3d', 'cgi', or 'graphic'. Stock sites index weird clay, flowers, or low-poly graphics under animation. Always search for realistic, cinematic footage.
5. CRITICAL FOR CALL TO ACTION / SUBSCRIBE: If the script mentions subscribing, liking, or following (e.g. 'abone olmayı unutma', 'subscribe'), the corresponding search term MUST be 'person tapping smartphone screen' or 'person scrolling phone in hands'. NEVER output 'subscribe' or 'click' (which causes stock sites to return weird models holding paper signs like 'SHOP NOW').
6. Each search term should consist of 2-4 simple, descriptive English words.
7. You must only return the json-array of strings. You must not return anything else. You must not return the script.
8. Reply with english search terms only.
{ordering_rule}
{custom_notes_constraint}
## Output Example:
{output_example}

## Context:
### Video Subject
{video_subject}

### Video Script
{video_script}

Please note that you must use English for generating video search terms; Chinese is not accepted.
""".strip()

    logger.info(f"subject: {video_subject}, amount: {amount}, match_script_order: {match_script_order}")

    search_terms = []
    response = ""
    for i in range(_max_retries):
        try:
            if app_config is None:
                response = _generate_response(prompt)
            else:
                response = _generate_response(prompt, app_config=app_config)
            if response.startswith("Error: "):
                logger.error(f"failed to generate video terms: {response}")
                return []
            search_terms = json.loads(_strip_code_fence(response))
            if not isinstance(search_terms, list) or not all(
                isinstance(term, str) for term in search_terms
            ):
                logger.error("response is not a list of strings.")
                continue

        except Exception as e:
            logger.warning(f"failed to generate video terms: {str(e)}")
            if response:
                match = re.search(r"\[.*]", response, re.DOTALL)
                if match:
                    try:
                        search_terms = json.loads(match.group())
                    except Exception as e:
                        logger.warning(f"failed to generate video terms: {str(e)}")

        if search_terms and len(search_terms) > 0:
            break
        if i < _max_retries - 1:
            logger.warning(f"failed to generate video terms, trying again... {i + 1}")

    # Sanitize each term to guarantee clean, relevant stock footage
    search_terms = sanitize_search_terms(search_terms, video_subject=video_subject)

    logger.success(f"completed: \n{search_terms}")
    return search_terms


# =============================================================================
# Social publishing metadata
#
# 根据视频主题和脚本生成发布到短视频平台时常用的 title、caption 和 hashtags。
# 这块能力只复用现有 LLM provider，不接入任何外部发布服务，也不影响视频生成主链路。
# =============================================================================

# 不同平台的文案长度和 hashtag 数量偏好不同。这里使用保守上限，避免模型返回
# 过长内容后调用方还需要二次裁剪。
SOCIAL_PLATFORMS = {
    "tiktok": {"title_max": 100, "caption_max": 2200, "hashtag_count": 5},
    "youtube_shorts": {"title_max": 100, "caption_max": 5000, "hashtag_count": 3},
    "instagram_reels": {"title_max": 125, "caption_max": 2200, "hashtag_count": 8},
    "facebook_reels": {"title_max": 125, "caption_max": 2200, "hashtag_count": 5},
}
DEFAULT_SOCIAL_PLATFORM = "tiktok"
DEFAULT_SOCIAL_LANGUAGE = "auto"
MAX_SOCIAL_SUBJECT_LENGTH = 500
MAX_SOCIAL_SCRIPT_LENGTH = 8000
MAX_SOCIAL_LANGUAGE_LENGTH = 64

SOCIAL_PLATFORM_LABELS = {
    "tiktok": "TikTok",
    "youtube_shorts": "YouTube Shorts",
    "instagram_reels": "Instagram Reels",
    "facebook_reels": "Facebook Reels",
}

# LLM 不可用时的通用兜底标签。这里故意不绑定某个国家或语种，保证 API
# 对中文、英文、越南语等不同场景都能返回可用结构。
DEFAULT_SOCIAL_HASHTAGS = [
    "#shorts",
    "#viral",
    "#trending",
    "#fyp",
    "#video",
    "#reels",
    "#creator",
    "#content",
]


def _resolve_social_platform(platform: str | None) -> str:
    value = (platform or "").strip().lower()
    return value if value in SOCIAL_PLATFORMS else DEFAULT_SOCIAL_PLATFORM


def _normalize_social_language(language: str | None) -> str:
    value = (language or DEFAULT_SOCIAL_LANGUAGE).strip()
    if len(value) > MAX_SOCIAL_LANGUAGE_LENGTH:
        logger.warning(
            "social metadata language is too long and will be truncated to "
            f"{MAX_SOCIAL_LANGUAGE_LENGTH} characters."
        )
        value = value[:MAX_SOCIAL_LANGUAGE_LENGTH]
    return value or DEFAULT_SOCIAL_LANGUAGE


def _limit_social_text(text: str | None, max_length: int, field_name: str) -> str:
    value = (text or "").strip()
    if len(value) <= max_length:
        return value

    # API 层会限制长度；这里继续兜底，是为了保护内部调用或未来 WebUI
    # 直接调用时不会把超长内容发送给模型，避免 token 成本异常。
    logger.warning(
        f"{field_name} is too long and will be truncated to {max_length} characters."
    )
    return value[:max_length]


def _social_language_instruction(language: str | None) -> str:
    language = _normalize_social_language(language)
    if language.lower() == DEFAULT_SOCIAL_LANGUAGE:
        return (
            "Use the same language as the video subject and script. If the subject "
            "and script use different languages, prefer the script language."
        )

    return f'Write "title" and "caption" in this language: {language}.'


def _clamp_text(text, max_length: int) -> str:
    value = ("" if text is None else str(text)).strip()
    if max_length and len(value) > max_length:
        return value[:max_length].rstrip()
    return value


def _normalize_hashtags(raw, count: int) -> List[str]:
    """
    将 LLM 返回的 hashtag 统一整理成 `#tag` 格式。

    LLM 可能返回字符串、数组、带空格的词组、重复标签或包含标点的内容。
    这里集中清洗，可以让接口响应结构稳定，也避免平台发布时出现空标签、
    重复标签或不符合常见格式的 hashtag。
    """
    if isinstance(raw, str):
        candidates = re.split(r"[\s,]+", raw)
    elif isinstance(raw, (list, tuple)):
        # 数组里的每一项视为一个完整标签，因此 "du lich" 会变成
        # "#dulich"，而不是拆成两个标签。
        candidates = [str(entry) for entry in raw]
    else:
        candidates = []

    seen = set()
    result: List[str] = []
    for item in candidates:
        tag = re.sub(r"[^\w]", "", item, flags=re.UNICODE)
        if not tag:
            continue
        key = tag.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(f"#{tag}")
        if count and len(result) >= count:
            break
    return result


def build_social_metadata_prompt(
    video_subject: str,
    video_script: str = "",
    language: str = DEFAULT_SOCIAL_LANGUAGE,
    platform: str = DEFAULT_SOCIAL_PLATFORM,
) -> str:
    video_subject = _limit_social_text(
        video_subject, MAX_SOCIAL_SUBJECT_LENGTH, "video_subject"
    )
    video_script = _limit_social_text(
        video_script, MAX_SOCIAL_SCRIPT_LENGTH, "video_script"
    )
    platform = _resolve_social_platform(platform)
    spec = SOCIAL_PLATFORMS[platform]
    label = SOCIAL_PLATFORM_LABELS.get(platform, platform)
    language_instruction = _social_language_instruction(language)

    prompt = f"""
# Role: Short-Video Social Media Copywriter

## Goal
Write engaging publishing metadata for a short video that will be posted on {label}.

## Constraints
1. Respond ONLY with a single valid minified JSON object. No markdown, no code fences, no commentary.
2. The JSON must contain exactly these keys: "title", "caption", "hashtags".
3. "title": a catchy hook, at most {spec["title_max"]} characters.
4. "caption": an engaging description that ends with a call to action, at most {spec["caption_max"]} characters. Do not put hashtags inside the caption.
5. "hashtags": a JSON array of exactly {spec["hashtag_count"]} strings. Each must start with "#", contain no spaces, and be relevant to the topic and to {label}.
6. {language_instruction}

## Output Example
{{"title":"...","caption":"...","hashtags":["#example","#video"]}}

## Context
### Video Subject
{video_subject}

### Video Script
{video_script}
""".strip()
    return prompt


def _parse_social_metadata(response: str, platform: str) -> dict:
    spec = SOCIAL_PLATFORMS[_resolve_social_platform(platform)]

    data = None
    try:
        data = json.loads(_strip_code_fence(response))
    except Exception:
        # 部分模型会在 JSON 外层包一段说明文字或 markdown fence。
        # API 调用方只需要稳定结构，所以这里尝试提取第一个 JSON object。
        match = re.search(r"\{.*\}", response or "", re.DOTALL)
        if match:
            data = json.loads(match.group())

    if not isinstance(data, dict):
        raise ValueError("social metadata response is not a JSON object")

    title = _clamp_text(data.get("title", ""), spec["title_max"])
    caption = _clamp_text(data.get("caption", ""), spec["caption_max"])
    hashtags = _normalize_hashtags(data.get("hashtags", []), spec["hashtag_count"])

    if not title and not caption:
        raise ValueError("social metadata response is missing both title and caption")

    return {"title": title, "caption": caption, "hashtags": hashtags}


def _fallback_social_metadata(
    video_subject: str, video_script: str, platform: str
) -> dict:
    spec = SOCIAL_PLATFORMS[_resolve_social_platform(platform)]
    subject = (video_subject or "").strip()
    script = (video_script or "").strip()

    title = subject
    if not title and script:
        # 没有主题时，用脚本第一句兜底生成 title，避免接口返回空标题。
        title = re.split(r"(?<=[.!?。！？])\s+", script)[0]

    return {
        "title": _clamp_text(title, spec["title_max"]),
        "caption": _clamp_text(script or subject, spec["caption_max"]),
        "hashtags": _normalize_hashtags(DEFAULT_SOCIAL_HASHTAGS, spec["hashtag_count"]),
    }


def generate_social_metadata(
    video_subject: str,
    video_script: str = "",
    language: str = DEFAULT_SOCIAL_LANGUAGE,
    platform: str = DEFAULT_SOCIAL_PLATFORM,
) -> dict:
    """
    生成短视频发布文案元数据。

    返回结构固定为 `{"title": str, "caption": str, "hashtags": List[str]}`。
    如果 LLM 不可用或返回格式异常，会降级为通用启发式结果，保证 API
    调用方始终拿到可展示、可发布前编辑的数据结构。
    """
    platform = _resolve_social_platform(platform)
    language = _normalize_social_language(language)
    video_subject = _limit_social_text(
        video_subject, MAX_SOCIAL_SUBJECT_LENGTH, "video_subject"
    )
    video_script = _limit_social_text(
        video_script, MAX_SOCIAL_SCRIPT_LENGTH, "video_script"
    )
    prompt = build_social_metadata_prompt(
        video_subject=video_subject,
        video_script=video_script,
        language=language,
        platform=platform,
    )
    logger.info(f"generating social metadata: platform={platform}, language={language}")

    response = ""
    for i in range(_max_retries):
        try:
            response = _generate_response(prompt)
            if isinstance(response, str) and "Error: " in response:
                logger.error(f"failed to generate social metadata: {response}")
                break
            metadata = _parse_social_metadata(response, platform)
            logger.success(f"completed: \n{metadata}")
            return metadata
        except Exception as e:
            logger.warning(f"failed to parse social metadata: {str(e)}")

        if i < _max_retries - 1:
            logger.warning(
                f"failed to generate social metadata, trying again... {i + 1}"
            )

    logger.warning("falling back to heuristic social metadata")
    return _fallback_social_metadata(video_subject, video_script, platform)


# =============================================================================
# Viral Social Media & Shorts Pack (3 High-CTR Titles, Description, Hashtags)
# =============================================================================

def build_social_pack_prompt(
    video_subject: str,
    video_script: str = "",
    language: str = DEFAULT_SOCIAL_LANGUAGE,
) -> str:
    video_subject = _limit_social_text(
        video_subject, MAX_SOCIAL_SUBJECT_LENGTH, "video_subject"
    )
    video_script = _limit_social_text(
        video_script, MAX_SOCIAL_SCRIPT_LENGTH, "video_script"
    )
    language_instruction = _social_language_instruction(language)

    prompt = f"""
# Role: Viral Short-Video Copywriter & Social Media Growth Strategist (YouTube Shorts, TikTok, Instagram Reels)

## Goal
Generate a high-converting "Viral Social Media Pack" for this short video to maximize views, Click-Through-Rate (CTR), watch time, and engagement.

## Requirements
1. Respond ONLY with a single valid minified JSON object. No markdown, no code fences, no commentary.
2. The JSON must contain exactly these keys: "titles", "description", "hashtags".
3. "titles": An array of exactly 3 different high-CTR viral title options:
   - Option 1 (Curiosity Hook / Question): Makes viewers stop scrolling with suspense or an intriguing question.
   - Option 2 (Numbers / Surprising Fact): High curiosity using numbers, statistics, or shocking facts.
   - Option 3 (Bold / Punchy Statement): Short, punchy, high-impact curiosity gap statement.
   Each title must be under 90 characters, clean, and catchy.
4. "description": An engaging short-form video caption (100-300 characters) that hooks viewers and ends with an engaging Call-to-Action (CTA) (e.g. "Daha fazlası için videoyu beğenmeyi ve abone olmayı unutmayın!"). Do NOT include hashtags in the description text.
5. "hashtags": An array of 8 to 12 viral and relevant hashtags (e.g. #shorts, #viral, #keşfet, #fyp, plus topic-specific tags). Each hashtag must start with "#", contain no spaces or special symbols.
6. {language_instruction}

## Output JSON Example
{{"titles":["Bunu Biliyor Muydunuz? Şok Edici Gerçek!","1000 Kat Hızlı: Bilmeniz Gereken 3 Şey","Asla İnanmayacağınız O Gizem"],"description":"Bu videoda herkesin merak ettiği o gerçeği açığa çıkarıyoruz! Sonuna kadar izleyin ve fikirlerinizi yorumlarda paylaşın. Abone olmayı unutmayın!","hashtags":["#shorts","#viral","#trend","#keşfet","#bilgi","#fyp","#foryou","#ilginç"]}}

## Video Context
### Subject:
{video_subject}

### Script:
{video_script}
""".strip()
    return prompt


def _parse_social_pack(response: str) -> dict:
    data = None
    try:
        data = json.loads(_strip_code_fence(response))
    except Exception:
        match = re.search(r"\{.*\}", response or "", re.DOTALL)
        if match:
            try:
                data = json.loads(match.group())
            except Exception:
                pass

    if not isinstance(data, dict):
        raise ValueError("social pack response is not a JSON object")

    raw_titles = data.get("titles", [])
    if isinstance(raw_titles, str):
        raw_titles = [raw_titles]
    elif not isinstance(raw_titles, list):
        raw_titles = []

    titles = [_clamp_text(t, 100) for t in raw_titles if t and str(t).strip()]
    description = _clamp_text(data.get("description", "") or data.get("caption", ""), 1500)
    hashtags = _normalize_hashtags(data.get("hashtags", []), 12)

    if not titles and not description:
        raise ValueError("social pack response is missing both titles and description")

    return {
        "titles": titles[:5] if titles else [],
        "description": description,
        "hashtags": hashtags,
    }


def _fallback_social_pack(video_subject: str, video_script: str) -> dict:
    subject = (video_subject or "").strip()
    script = (video_script or "").strip()

    base_title = subject
    if not base_title and script:
        base_title = re.split(r"(?<=[.!?。！？])\s+", script)[0]
    base_title = _clamp_text(base_title, 70) or "İnanılmaz Video"

    titles = [
        f"Bunu Biliyor muydunuz? {base_title}",
        f"{base_title}: Bilmeniz Gerekenler!",
        f"Gerçek Ortaya Çıktı: {base_title}",
    ]

    desc = _clamp_text(script or subject, 500)
    if desc:
        desc += "\n\nDaha fazlası için beğenmeyi ve abone olmayı unutmayın! 👍"
    else:
        desc = f"{base_title} hakkında harika bir video! Takipte kalın."

    hashtags = _normalize_hashtags(
        DEFAULT_SOCIAL_HASHTAGS + ["#keşfet", "#fyp", "#trend", "#shortsvideo"], 10
    )

    return {
        "titles": titles,
        "description": desc,
        "hashtags": hashtags,
    }


def generate_social_pack(
    video_subject: str,
    video_script: str = "",
    language: str = DEFAULT_SOCIAL_LANGUAGE,
) -> dict:
    """
    Generates a viral social media pack containing 3 high-CTR titles,
    1 engaging description/caption, and 8-12 hashtags.
    """
    video_subject = _limit_social_text(
        video_subject, MAX_SOCIAL_SUBJECT_LENGTH, "video_subject"
    )
    video_script = _limit_social_text(
        video_script, MAX_SOCIAL_SCRIPT_LENGTH, "video_script"
    )
    language = _normalize_social_language(language)
    prompt = build_social_pack_prompt(
        video_subject=video_subject,
        video_script=video_script,
        language=language,
    )
    logger.info(f"generating viral social pack: subject='{video_subject[:50]}'...")

    for i in range(_max_retries):
        try:
            response = _generate_response(prompt)
            if isinstance(response, str) and "Error: " in response:
                logger.error(f"failed to generate social pack: {response}")
                break
            pack = _parse_social_pack(response)
            if len(pack.get("titles", [])) > 0:
                logger.success(
                    f"social pack generated successfully: {len(pack['titles'])} titles, {len(pack.get('hashtags', []))} hashtags"
                )
                return pack
        except Exception as e:
            logger.warning(f"failed to parse social pack: {str(e)}")

        if i < _max_retries - 1:
            logger.warning(f"retrying social pack generation... {i + 1}")

    logger.warning("falling back to heuristic social pack")
    return _fallback_social_pack(video_subject, video_script)


# =============================================================================
# Viral Hook & Retention Score Analyzer
# =============================================================================

def build_hook_analysis_prompt(
    video_subject: str,
    video_script: str = "",
    language: str = DEFAULT_SOCIAL_LANGUAGE,
) -> str:
    video_subject = _limit_social_text(
        video_subject, MAX_SOCIAL_SUBJECT_LENGTH, "video_subject"
    )
    video_script = _limit_social_text(
        video_script, MAX_SOCIAL_SCRIPT_LENGTH, "video_script"
    )
    language_instruction = _social_language_instruction(language)

    prompt = f"""
# Role: Elite Short-Form Video Retention & Viral Hook Strategist (TikTok, YouTube Shorts, Instagram Reels)

## Goal
Critically analyze the first 3-5 seconds (the "Hook") of this video script. Evaluate its ability to stop viewers from scrolling, create a massive curiosity gap, and maximize 3-second retention rate. Then provide 3 significantly stronger viral hook rewrites.

## Evaluation Criteria:
1. Curiosity Gap: Does it create an irresistible question or mystery?
2. Pattern Interrupt: Does it break the viewer's autopilot scroll?
3. Clarity & Brevity: Is it concise, punchy, and free of fluff?
4. Stakes: Does the viewer feel they will miss out if they swipe away?

## Constraints
1. Respond ONLY with a single valid minified JSON object. No markdown, no code fences, no commentary.
2. The JSON must contain exactly these keys: "score", "grade", "hook_text", "critique", "alternatives".
3. "score": An integer between 0 and 100 representing retention power.
4. "grade": One of: "🔥 Mükemmel Kanca" (85-100), "⚡ İyi Kanca" (65-84), or "⚠️ Geliştirilmeli" (<65).
5. "hook_text": The extracted opening 1-2 sentences from the script.
6. "critique": A sharp, 1-2 sentence actionable feedback in the requested language explaining what works and what is weak.
7. "alternatives": An array of exactly 3 different high-impact, punchy hook rewrites (each under 100 characters):
   - Option 1 (Curiosity Gap / Intriguing Question)
   - Option 2 (Shocking Fact / High Stakes Data)
   - Option 3 (Direct Challenge / "Sakın Yapmayın" or Bold Statement)
8. {language_instruction}

## Output JSON Example
{{"score":78,"grade":"⚡ İyi Kanca","hook_text":"Çocukken yaz tatili sonsuz gibi gelirken yıllar sonra çok hızlı geçer.","critique":"Güzel bir tespit fakat ilk 2 saniyede izleyiciyi doğrudan içine çekecek çarpıcı bir soru veya merak boşluğu eksik.","alternatives":["Bunu hayatınız boyunca yanlış biliyordunuz: Zaman neden yaşlandıkça hızlanır?","1 yıl, çocukken hayatınızın %20'si iken şimdi sadece %2'si! İşte sırrı.","Zaman aslında hızlanmıyor; beyniniz sizi kandırıyor!"]}}

## Video Context
### Subject:
{video_subject}

### Script:
{video_script}
""".strip()
    return prompt


def _parse_hook_analysis(response: str, fallback_script: str = "") -> dict:
    data = None
    try:
        data = json.loads(_strip_code_fence(response))
    except Exception:
        match = re.search(r"\{.*\}", response or "", re.DOTALL)
        if match:
            try:
                data = json.loads(match.group())
            except Exception:
                pass

    if not isinstance(data, dict):
        raise ValueError("hook analysis response is not a JSON object")

    score = int(data.get("score", 70))
    score = max(10, min(99, score))

    grade = str(data.get("grade", ""))
    if not grade:
        if score >= 85:
            grade = "🔥 Mükemmel Kanca"
        elif score >= 65:
            grade = "⚡ İyi Kanca"
        else:
            grade = "⚠️ Geliştirilmeli"

    hook_text = str(data.get("hook_text", "")).strip()
    if not hook_text and fallback_script:
        hook_text = re.split(r"(?<=[.!?。！？])\s+", fallback_script)[0]

    critique = str(data.get("critique", "")).strip() or "Kanca incelendi."

    raw_alt = data.get("alternatives", [])
    if isinstance(raw_alt, str):
        raw_alt = [raw_alt]
    elif not isinstance(raw_alt, list):
        raw_alt = []

    alternatives = [str(a).strip() for a in raw_alt if str(a).strip()][:3]

    return {
        "score": score,
        "grade": grade,
        "hook_text": hook_text[:200],
        "critique": critique[:500],
        "alternatives": alternatives,
    }


def _fallback_hook_analysis(video_subject: str, video_script: str) -> dict:
    script = (video_script or "").strip()
    first_sentence = ""
    if script:
        first_sentence = re.split(r"(?<=[.!?。！？])\s+", script)[0]
    first_sentence = first_sentence or video_subject or "Bu videodaki inanılmaz gerçek."

    subj = video_subject or "bu konu"

    return {
        "score": 75,
        "grade": "⚡ İyi Kanca",
        "hook_text": first_sentence[:200],
        "critique": "Açılış anlaşılır ancak izleyicide kaydırmayı önleyecek daha acil bir merak unsuru eklenebilir.",
        "alternatives": [
            f"Bunu hayatınız boyunca yanlış biliyordunuz: {subj}!",
            f"Her 10 kişiden 9'unun farkında olmadığı o gerçek!",
            f"Sakın geçmeyin: {subj} hakkında bilmeniz gereken tek şey!",
        ],
    }


def analyze_hook(
    video_subject: str,
    video_script: str = "",
    language: str = DEFAULT_SOCIAL_LANGUAGE,
) -> dict:
    """
    Analyzes the opening hook (first 3 seconds) of a video script,
    scores retention (0-100), and suggests 3 viral hook rewrites.
    """
    video_subject = _limit_social_text(
        video_subject, MAX_SOCIAL_SUBJECT_LENGTH, "video_subject"
    )
    video_script = _limit_social_text(
        video_script, MAX_SOCIAL_SCRIPT_LENGTH, "video_script"
    )
    language = _normalize_social_language(language)

    prompt = build_hook_analysis_prompt(
        video_subject=video_subject,
        video_script=video_script,
        language=language,
    )
    logger.info(f"analyzing hook for video: subject='{video_subject[:50]}'...")

    for i in range(_max_retries):
        try:
            response = _generate_response(prompt)
            if isinstance(response, str) and "Error: " in response:
                logger.error(f"failed to analyze hook: {response}")
                break
            analysis = _parse_hook_analysis(response, fallback_script=video_script)
            if len(analysis.get("alternatives", [])) > 0:
                logger.success(
                    f"hook analysis completed: score={analysis['score']}, grade='{analysis['grade']}'"
                )
                return analysis
        except Exception as e:
            logger.warning(f"failed to parse hook analysis: {str(e)}")

        if i < _max_retries - 1:
            logger.warning(f"retrying hook analysis... {i + 1}")

    logger.warning("falling back to heuristic hook analysis")
    return _fallback_hook_analysis(video_subject, video_script)


def build_thumbnail_prompt_builder(
    video_subject: str,
    video_script: str = "",
    language: str = DEFAULT_SOCIAL_LANGUAGE,
) -> str:
    prompt = f"""
You are a world-class YouTube Shorts & TikTok Thumbnail Art Director specializing in viral, 9:16 high-CTR (Click-Through Rate) thumbnails with dramatic visual storytelling (like MrBeast, Vox, and top documentary creators).

Based on the provided video subject and script, generate a comprehensive, highly creative visual concept and an exact ChatGPT / DALL-E 3 prompt.

## Design Requirements:
1. **Aspect Ratio:** 9:16 vertical (for YouTube Shorts / TikTok / Reels).
2. **Typography (Top 25%):** Bold, massive 3D text in Turkish with high contrast (bright yellow, intense red, or pure white with thick black outline and dramatic drop shadow).
3. **Central Subject:** Emotional, relatable human character or prominent focus object matching the opening hook of the video.
4. **Visual Metaphors & Curiosity Magnets:** Include contrasting visual elements that tell a story (e.g., fast spinning clocks with motion blur, a "Dün" polaroid picture vs "Bugün" thought bubble, split before/after, dramatic scale differences).
5. **Lighting & Style:** Cinematic lighting, volumetric glow, high dynamic range, hyper-detailed photography, high color saturation.

## Output Format
Return strictly a single valid JSON object with NO markdown fence or extra text:
{{
  "suggested_title": "Büyük Harflerle Çarpıcı 3D Başlık (Türkçe)",
  "visual_concept": "Görselin Türkçe kısa özeti ve hikaye anlatımı",
  "prompt": "An exact, hyper-detailed English prompt ready to copy-paste directly into ChatGPT or DALL-E 3 to produce a stunning 9:16 vertical thumbnail."
}}

## Video Context
### Subject:
{video_subject}

### Script:
{video_script}
""".strip()
    return prompt


def _parse_thumbnail_prompt(response: str, video_subject: str = "") -> dict:
    data = None
    try:
        data = json.loads(_strip_code_fence(response))
    except Exception:
        match = re.search(r"\{.*\}", response or "", re.DOTALL)
        if match:
            try:
                data = json.loads(match.group())
            except Exception:
                pass

    if not isinstance(data, dict):
        raise ValueError("thumbnail prompt response is not a valid JSON object")

    suggested_title = str(data.get("suggested_title", "")).strip() or (video_subject or "ŞOK GERÇEK").upper()
    visual_concept = str(data.get("visual_concept", "")).strip() or "Videonun konusunu anlatan çarpıcı 9:16 dikey kapak görseli."
    prompt_text = str(data.get("prompt", "")).strip()

    if not prompt_text:
        raise ValueError("missing prompt field in response")

    return {
        "suggested_title": suggested_title[:150],
        "visual_concept": visual_concept[:300],
        "prompt": prompt_text,
    }


def _fallback_thumbnail_prompt(video_subject: str, video_script: str = "") -> dict:
    subj = (video_subject or "İnanılmaz Gerçek").strip()
    title_upper = subj.upper()
    prompt_text = (
        f"A viral, high-CTR 9:16 vertical YouTube Shorts thumbnail for a video titled '{subj}'. "
        f"At the very top 25%, bold massive 3D text in vibrant yellow and fire-red with thick black outline: '{title_upper}'. "
        f"In the center, a dramatic and emotional main character looking directly at the camera or in deep thought, "
        f"surrounded by visual storytelling elements and metaphors representing {subj}. "
        f"Dramatic cinematic volumetric lighting, spinning motion blur accents, hyper-realistic, 8k resolution, "
        f"rich vibrant colors, ultra-high contrast YouTube thumbnail aesthetic."
    )
    return {
        "suggested_title": title_upper,
        "visual_concept": f"{subj} konusuna odaklanan, yüksek tıklama alan 9:16 dikey YouTube Shorts kapak konsepti.",
        "prompt": prompt_text,
    }


def generate_thumbnail_prompt(
    video_subject: str,
    video_script: str = "",
    language: str = DEFAULT_SOCIAL_LANGUAGE,
) -> dict:
    """
    Generates a viral 9:16 YouTube Shorts thumbnail prompt for ChatGPT / DALL-E 3
    based on the video subject and script.
    """
    video_subject = _limit_social_text(video_subject, MAX_SOCIAL_SUBJECT_LENGTH, "video_subject")
    video_script = _limit_social_text(video_script, MAX_SOCIAL_SCRIPT_LENGTH, "video_script")
    language = _normalize_social_language(language)

    prompt = build_thumbnail_prompt_builder(
        video_subject=video_subject,
        video_script=video_script,
        language=language,
    )
    logger.info(f"generating thumbnail prompt for video: subject='{video_subject[:50]}'...")

    for i in range(_max_retries):
        try:
            response = _generate_response(prompt)
            if isinstance(response, str) and "Error: " in response:
                logger.error(f"failed to generate thumbnail prompt: {response}")
                break
            result = _parse_thumbnail_prompt(response, video_subject=video_subject)
            logger.success("thumbnail prompt generated successfully")
            return result
        except Exception as e:
            logger.warning(f"failed to parse thumbnail prompt: {str(e)}")

        if i < _max_retries - 1:
            logger.warning(f"retrying thumbnail prompt generation... {i + 1}")

# =============================================================================
# Intelligent Storyboard Planner (Cümle + Görsel + Ekran Yazısı Kurgu Planı)
# =============================================================================

def build_storyboard_prompt(
    video_subject: str,
    language: str = "tr",
    scene_count: int = 5,
    custom_requirements: str = "",
    existing_script: str = "",
    allow_screen_text: bool = True,
    allow_stat: bool = True,
    allow_progress: bool = True,
    allow_comparison: bool = True,
    graphic_position: str = "auto",
    custom_notes: str = "",
) -> str:
    lang_name = "Turkish" if language in ["tr", "tr-TR", "tr_TR"] else "English" if language.startswith("en") else language or "Turkish"
    extra_req = f"\nAdditional User Requirements: {custom_requirements}" if custom_requirements else ""
    if custom_notes and custom_notes.strip():
        extra_req += f"\n\n### Specific Director Instructions (Do's and Don'ts for this Video):\n{custom_notes.strip()}\n(CRITICAL: Strictly adhere to these instructions. Incorporate requested visual elements/styles, and strictly exclude any forbidden/unwanted visual elements or themes in visual_prompt and stock_search_terms.)"
    script_context = f"\nUse or adapt this existing script:\n{existing_script}" if existing_script else ""

    effective_scene_count = scene_count if (scene_count and scene_count > 1) else 5

    screen_text_instruction = (
        f'5. `screen_text`: Viral on-screen punchline / kinetic title in {lang_name} (2-4 WORDS ONLY, ALL CAPS, e.g. "GİZLİ PROJE", "1945 YILI", "ŞOK GERÇEK").'
        if allow_screen_text
        else '5. `screen_text`: KULLANICI ÜST BAŞLIKLARI KAPATTI. Tüm sahneler için `screen_text: ""` (boş dize) ver. Kesinlikle ekran yazısı üretme!'
    )

    mg_restrictions = []
    if not allow_stat:
        mg_restrictions.append("- SAYAÇ VE İSTATİSTİK KARTLARI KAPATILDI: Kesinlikle 'stat' kartı üretme!")
    if not allow_progress:
        mg_restrictions.append("- İLERLEME ÇUBUĞU KAPATILDI: Kesinlikle 'progress' çubuğu üretme!")
    if not allow_comparison:
        mg_restrictions.append("- KARŞILAŞTIRMA KARTI KAPATILDI: Kesinlikle 'comparison' kartı üretme!")
    if not allow_stat and not allow_progress and not allow_comparison:
        mg_restrictions.append("- TÜM HAREKETLİ GRAFİKLER KULLANICI TARAFINDAN KAPATILDI: Her sahne için `\"motion_graphic\": null` yap! Hiçbir grafik üretme!")

    restrictions_text = "\n".join(mg_restrictions)

    if graphic_position == "top":
        pos_instruction = "- KONUMLANDIRMA: Grafikler için daima `\"position\": \"top\"` seç (merkezi ve altyazıyı açık bırakır)."
    elif graphic_position == "bottom":
        pos_instruction = "- KONUMLANDIRMA: Grafikler için daima `\"position\": \"bottom\"` seç (altyazının üstünde güvenli bölgede durur)."
    elif graphic_position == "center":
        pos_instruction = "- KONUMLANDIRMA: Grafikler için `\"position\": \"center\"` seç."
    else:
        pos_instruction = (
            "- KRİTİK GÖRSEL ODAK VE ALTYAZI KORUMASI (ÖNEMLİ!):\n"
            "  Grafikler ana görüntüyü veya altyazıları ASLA kapatmamalıdır! Ekranda önemli bir nesne (avuçtaki tohumlar, çiçek, insan yüzü, cihaz, el vb.) varsa grafik ASLA o nesnenin üzerine konulmamalıdır.\n"
            "  Varsayılan olarak daima `\"position\": \"top\"` (üst kısım) tercih et (bu hem merkezi ana odağı hem de alt kısımdaki altyazıları tamamen açık ve net tutar). Yalnızca üst kısımda çok baskın bir ana nesne varsa `\"position\": \"bottom\"` kullan."
        )

    return f"""
# Role: Professional Viral Video Director & Storyboard Architect

## Goal:
Plan an elite, cinematic, high-retention video storyboard for TikTok, YouTube Shorts, and Instagram Reels.
The video subject is: "{video_subject}"
Number of scenes: {effective_scene_count} (if user specified specific steps in the prompt, adapt scene count to match those steps naturally, between 4 to 7 scenes)
Narration Language: {lang_name}
{extra_req}
{script_context}

## Instructions:
For each sequential scene (1 to {effective_scene_count}), create:
1. `scene_index`: integer (1 to {effective_scene_count}).
2. `sentence`: Exactly what is spoken by the voiceover during this scene in {lang_name}. Must be punchy, dramatic, compelling, concise (10-18 words per scene).
3. `stock_search_terms`: Exactly 2 to 4 concrete English words describing the physical action or subject, optimized for stock footage search on Pexels / Pixabay (e.g. "coffee harvest cherries", "coffee beans roasting", "coffee grinder machine", "pour over coffee", "steaming coffee cup"). DO NOT include buzzwords like 'cinematic', '8k', 'photorealistic', 'lighting'. Only concrete physical search keywords!
   - KRİTİK STOK ARAMA KURALI: Somut eylemler ve aletler kullan! Örneğin sulama için kesinlikle "watering planted seed" gibi soyut tamlamalar yazma (stok siteleri bunu yağmur veya ayrık otu sanır); onun yerine "watering plant soil", "watering can plant" veya "gardener watering plant" gibi somut arama kelimeleri kullan!
   - Tohum ekimi için: "planting seed soil" veya "hands planting seed".
   - Filizlenme için: "seedling growing soil timelapse" veya "sprout emerging soil".
   - Çiçek açma için: "flower blooming timelapse" veya "rose blooming timelapse".
4. `visual_prompt`: Detailed, photorealistic English visual prompt describing the scene for Fooocus AI image generator (RTX 4050 / Juggernaut XL). Must describe realistic subjects, camera angle, volumetric dramatic lighting, 8k, photorealistic.
{screen_text_instruction}
6. `ken_burns`: Camera motion ("zoom-in", "pan-left", "zoom-out", or "pan-right").
7. `motion_graphic`: OPTIONAL object for animated Remotion motion graphics.
   CRITICAL GUIDELINES:
   {restrictions_text}
   {pos_instruction}
   - DO NOT force motion graphics onto every scene! Most scenes should be purely visual (`"motion_graphic": null`).
   - DO NOT invent or fabricate fake statistics or random numbers!
   - ONLY include `motion_graphic` if the scene's voiceover naturally discusses a real metric, date/year, percentage, duration (e.g. "100+ YIL", "1518", "%85"), a direct Before/After contrast ("ÖNCESİ" vs "SONRASI"), or a clear progress stage.
   - If no natural graphic is needed for this scene, set `"motion_graphic": null`.
   - When applicable, format as:
     For a stat / metric / date:
     {{"type": "stat", "mode": "overlay", "position": "top", "title": "TARİHİ YAŞ", "stat_value": "100+ YIL", "stat_label": "Antika Ahşap Gövde"}}
     For a before vs after comparison:
     {{"type": "comparison", "mode": "overlay", "position": "top", "title": "DÖNÜŞÜM", "comparison_left_label": "ÖNCESİ", "comparison_left_val": "Yıpranmış Yüzey", "comparison_right_label": "SONRASI", "comparison_right_val": "Kusursuz Vernik"}}
     For a progress / milestone:
     {{"type": "progress", "mode": "overlay", "position": "top", "title": "AŞAMA İLERLEMESİ", "progress_value": 80, "progress_label": "Vernikleme & Koruma"}}

8. `transition`: Cinematic transition to the NEXT scene ("fade", "slide-left", "slide-right", "wipe", "flip", or "cut"). Default to "fade" for smooth cinematic flow, "slide-left" or "wipe" for fast-paced modern pacing.

## Output Format:
Return ONLY a valid JSON array of objects. Do not include markdown formatting or commentary.
Example:
[
  {{
    "scene_index": 1,
    "sentence": "1945 yılında dünyanın en gizli sığınağında başlatılan bu deney, insanlık tarihini değiştirecekti.",
    "stock_search_terms": "vintage underground laboratory",
    "visual_prompt": "Cinematic underground bunker laboratory in 1945, glowing vacuum tubes, amber lights, vintage computers, dramatic shadows, 8k photorealistic",
    "screen_text": "GİZLİ 1945 DENEYİ",
    "ken_burns": "zoom-in",
    "transition": "fade",
    "motion_graphic": {{
      "type": "stat",
      "mode": "overlay",
      "position": "top",
      "title": "TARİHİ BAŞLANGIÇ",
      "stat_value": "1945",
      "stat_label": "Deneyin Başlatıldığı Yıl"
    }}
  }},
  {{
    "scene_index": 2,
    "sentence": "Bilim insanları insan bilincini dijital bir ortama aktarmayı hedefliyorlardı.",
    "stock_search_terms": "neural network digital",
    "visual_prompt": "Futuristic glowing neural brain network transferring digital light pulses into retro computer terminal, moody volumetric lighting, photorealistic",
    "screen_text": "DİJİTAL BİLİNÇ",
    "ken_burns": "pan-left",
    "transition": "slide-left",
    "motion_graphic": null
  }}
]
""".strip()


def _parse_storyboard_plan(
    response: str,
    scene_count: int = 5,
    allow_screen_text: bool = True,
    allow_stat: bool = True,
    allow_progress: bool = True,
    allow_comparison: bool = True,
    graphic_position: str = "auto",
) -> List[dict]:
    clean = _strip_code_fence(response).strip()
    match = re.search(r"\[.*\]", clean, re.DOTALL)
    if match:
        clean = match.group(0)

    scenes = json.loads(clean)
    if not isinstance(scenes, list) or len(scenes) == 0:
        raise ValueError("Storyboard response is not a valid list")

    kb_cycle = ["zoom-in", "pan-left", "zoom-out", "pan-right"]
    normalized = []
    for idx, s in enumerate(scenes, 1):
        sentence = str(s.get("sentence", "")).strip()
        visual_prompt = str(s.get("visual_prompt", "")).strip()
        stock_search_terms = str(s.get("stock_search_terms", "")).strip()
        if not stock_search_terms and visual_prompt:
            # Fallback: extract 2-3 clean keywords
            clean_words = [
                w for w in re.split(r"[, \.\-]+", visual_prompt)
                if len(w) > 2 and w.lower() not in (
                    "cinematic", "photorealistic", "detailed", "lighting", "ultra",
                    "hyper", "close", "scene", "view", "representing", "shot", "8k"
                )
            ]
            stock_search_terms = " ".join(clean_words[:3]) or "cinematic scene"

        screen_text = str(s.get("screen_text", "")).strip().upper() if allow_screen_text else ""
        if allow_screen_text and not screen_text and sentence:
            words = sentence.split()
            screen_text = " ".join(words[:3]).upper()
        ken_burns = s.get("ken_burns") or kb_cycle[(idx - 1) % len(kb_cycle)]

        raw_mg = s.get("motion_graphic")
        motion_graphic = None
        if isinstance(raw_mg, dict) and raw_mg.get("type"):
            mg_type = str(raw_mg.get("type"))
            # Enforce allowed types
            type_allowed = (
                (mg_type == "stat" and allow_stat)
                or (mg_type == "progress" and allow_progress)
                or (mg_type == "comparison" and allow_comparison)
            )
            if type_allowed:
                pos = str(raw_mg.get("position", "")).lower()
                if graphic_position and graphic_position != "auto":
                    pos = graphic_position
                elif pos not in ("top", "bottom", "center"):
                    pos = "top"

                motion_graphic = {
                    "type": mg_type,
                    "mode": str(raw_mg.get("mode", "overlay")),
                    "position": pos,
                    "title": str(raw_mg.get("title", "")),
                    "stat_value": str(raw_mg.get("stat_value", "")),
                    "stat_label": str(raw_mg.get("stat_label", "")),
                    "comparison_left_label": str(raw_mg.get("comparison_left_label", "")),
                    "comparison_left_val": str(raw_mg.get("comparison_left_val", "")),
                    "comparison_right_label": str(raw_mg.get("comparison_right_label", "")),
                    "comparison_right_val": str(raw_mg.get("comparison_right_val", "")),
                    "progress_value": int(raw_mg.get("progress_value", 75)) if raw_mg.get("progress_value") is not None else 75,
                    "progress_label": str(raw_mg.get("progress_label", "")),
                }

        trans = str(s.get("transition", "fade")).strip().lower() or "fade"
        if trans not in ("fade", "slide-left", "slide-right", "wipe", "flip", "cut", "none"):
            trans = "fade"

        normalized.append({
            "scene_index": idx,
            "sentence": sentence,
            "stock_search_terms": stock_search_terms,
            "visual_prompt": visual_prompt,
            "screen_text": screen_text,
            "ken_burns": ken_burns,
            "transition": trans,
            "motion_graphic": motion_graphic,
        })
    return normalized


def _fallback_storyboard_plan(
    video_subject: str,
    language: str = "tr",
    scene_count: int = 5,
    allow_screen_text: bool = True,
) -> List[dict]:
    kb_cycle = ["zoom-in", "pan-left", "zoom-out", "pan-right"]
    scenes = []
    # Derive simple English subject keywords if possible
    base_term = " ".join(video_subject.split()[:3])
    for i in range(1, scene_count + 1):
        scenes.append({
            "scene_index": i,
            "sentence": f"{video_subject} ile ilgili çarpıcı sahne {i}.",
            "stock_search_terms": f"{base_term} scene {i}",
            "visual_prompt": f"Cinematic scene representing {video_subject}, high detail, 8k photorealistic, dramatic lighting, shot {i}",
            "screen_text": f"BÖLÜM {i}" if allow_screen_text else "",
            "ken_burns": kb_cycle[(i - 1) % len(kb_cycle)],
            "transition": "fade",
            "motion_graphic": None,
        })
    return scenes



def generate_storyboard_plan(
    video_subject: str,
    language: str = "tr",
    scene_count: int = 5,
    custom_requirements: str = "",
    existing_script: str = "",
    allow_screen_text: bool = True,
    allow_stat: bool = True,
    allow_progress: bool = True,
    allow_comparison: bool = True,
    graphic_position: str = "auto",
    custom_notes: str = "",
    app_config=None,
) -> List[dict]:
    """
    Generates a structured storyboard plan with sentences, Fooocus visual prompts,
    and on-screen punchline texts (ekran yazıları), adhering to enabled motion graphic types
    and obstacle-avoiding placement preferences.
    """
    prompt = build_storyboard_prompt(
        video_subject=video_subject,
        language=language,
        scene_count=scene_count,
        custom_requirements=custom_requirements,
        existing_script=existing_script,
        allow_screen_text=allow_screen_text,
        allow_stat=allow_stat,
        allow_progress=allow_progress,
        allow_comparison=allow_comparison,
        graphic_position=graphic_position,
        custom_notes=custom_notes,
    )
    logger.info(f"generating storyboard plan for '{video_subject[:50]}' ({scene_count} scenes)...")

    for i in range(_max_retries):
        try:
            response = _generate_response(prompt=prompt, app_config=app_config)
            if isinstance(response, str) and "Error: " in response:
                logger.error(f"failed to generate storyboard plan: {response}")
                break
            scenes = _parse_storyboard_plan(
                response,
                scene_count=scene_count,
                allow_screen_text=allow_screen_text,
                allow_stat=allow_stat,
                allow_progress=allow_progress,
                allow_comparison=allow_comparison,
                graphic_position=graphic_position,
            )
            if scenes:
                logger.success(f"storyboard plan generated successfully: {len(scenes)} scenes")
                return scenes
        except Exception as e:
            logger.warning(f"failed to parse storyboard plan: {e}")

        if i < _max_retries - 1:
            logger.warning(f"retrying storyboard plan generation... {i + 1}")

    logger.warning("falling back to heuristic storyboard plan")
    return _fallback_storyboard_plan(
        video_subject,
        language,
        scene_count=scene_count,
        allow_screen_text=allow_screen_text,
    )


if __name__ == "__main__":
    video_subject = "生命的意义是什么"
    script = generate_script(
        video_subject=video_subject, language="zh-CN", paragraph_number=1
    )
    print("######################")
    print(script)
    search_terms = generate_terms(
        video_subject=video_subject, video_script=script, amount=5
    )
    print("######################")
    print(search_terms)
