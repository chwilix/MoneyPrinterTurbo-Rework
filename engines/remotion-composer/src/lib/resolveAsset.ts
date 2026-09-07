import { staticFile } from "remotion";

const isRemoteAsset = (src: string): boolean =>
  src.startsWith("http://") ||
  src.startsWith("https://") ||
  src.startsWith("data:");

const isWindowsAbsolutePath = (src: string): boolean =>
  /^[A-Za-z]:[\\/]/.test(src);

/** Resolve public assets and absolute filesystem paths consistently. */
export function resolveAsset(src: string): string {
  if (!src || !src.trim()) {
    return "";
  }
  if (isRemoteAsset(src)) {
    return src;
  }

  let withoutScheme = src.replace(/^file:\/\//i, "");
  if (withoutScheme.startsWith("/MoneyPrinterTurbo/")) {
    withoutScheme = withoutScheme.slice("/MoneyPrinterTurbo/".length);
  }
  const clean = /^\/[A-Za-z]:[\\/]/.test(withoutScheme)
    ? withoutScheme.slice(1)
    : withoutScheme;

  if (clean.startsWith("/") || isWindowsAbsolutePath(clean)) {
    const posix = clean.replace(/\\/g, "/");
    return posix.startsWith("/") ? `file://${posix}` : `file:///${posix}`;
  }

  return staticFile(clean);
}
