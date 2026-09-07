# ==============================================================================
# MoneyPrinterTurboMax - Akıllı Canlı Kurulum Sihirbazı (Bootstrap Installer)
# ==============================================================================
param(
    [string]$InstallDir = "",
    [switch]$NoShortcuts,
    [switch]$NonInteractive
)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

function Write-Title {
    Clear-Host
    Write-Host "======================================================================" -ForegroundColor Cyan
    Write-Host "        MoneyPrinterTurboMax - Akilli Canli Kurulum Sihirbazi         " -ForegroundColor Yellow
    Write-Host "               (Otomatik Python, Node.js ve Remotion)                 " -ForegroundColor Green
    Write-Host "======================================================================" -ForegroundColor Cyan
    Write-Host ""
}

function Write-Step {
    param([string]$Step, [string]$Message)
    Write-Host "[$Step] " -NoNewline -ForegroundColor Yellow
    Write-Host $Message -ForegroundColor White
}

function Write-Success {
    param([string]$Message)
    Write-Host "  [OK] $Message" -ForegroundColor Green
}

function Write-Info {
    param([string]$Message)
    Write-Host "  [BILGI] $Message" -ForegroundColor Cyan
}

function Write-Err {
    param([string]$Message)
    Write-Host "  [HATA] $Message" -ForegroundColor Red
}

function Download-ZipWithProgress {
    param([string]$Url, [string]$OutZip, [string]$ExtractDir)
    Write-Info "Indiriliyor: $Url ..."
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $wc = New-Object System.Net.WebClient
    $wc.DownloadFile($Url, $OutZip)
    Write-Info "Dosyalar cikariliyor: $ExtractDir ..."
    if (Test-Path $ExtractDir) { Remove-Item -Recurse -Force $ExtractDir -ErrorAction SilentlyContinue }
    New-Item -ItemType Directory -Force -Path $ExtractDir | Out-Null
    Expand-Archive -Path $OutZip -DestinationPath $ExtractDir -Force
    Remove-Item -Force $OutZip -ErrorAction SilentlyContinue
}

# 1. Hedef Kurulum Dizini
Write-Title
if ([string]::IsNullOrWhiteSpace($InstallDir)) {
    $defaultPath = Join-Path $env:USERPROFILE "MoneyPrinterTurboMax"
    Write-Host "Kurulum dizinini secin (Varsayilan icin Enter'a basin):" -ForegroundColor Cyan
    Write-Host "Varsayilan: $defaultPath" -ForegroundColor DarkGray
    $userChoice = Read-Host "Hedef Dizin"
    if ([string]::IsNullOrWhiteSpace($userChoice)) {
        $InstallDir = $defaultPath
    } else {
        $InstallDir = $userChoice.Trim().Trim('"').Trim("'")
    }
}
$InstallDir = $InstallDir.Trim().Trim('"').Trim("'")

Write-Info "Kurulum Dizini: $InstallDir"
if (-not (Test-Path $InstallDir)) {
    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
}

$toolsDir = Join-Path $InstallDir "tools"
New-Item -ItemType Directory -Force -Path $toolsDir | Out-Null

$gitToolsDir = Join-Path $toolsDir "git"
$nodeToolsDir = Join-Path $toolsDir "node"
$uvToolsDir = Join-Path $toolsDir "uv"

# Oturum PATH guncelleme
$env:PATH = "$nodeToolsDir;$gitToolsDir\cmd;$uvToolsDir;$env:PATH"

# 2. Git Kontrolu & Kurulumu
Write-Host ""
Write-Step "1/5" "Git Versiyon Kontrol Sistemi Denetleniyor..."
$hasGit = (Get-Command git -ErrorAction SilentlyContinue) -ne $null

if (-not $hasGit) {
    Write-Info "Sistemde Git bulunamadi. Tasinabilir MinGit kuruluyor..."
    $minGitZip = Join-Path $env:TEMP "mingit.zip"
    $minGitUrl = "https://github.com/git-for-windows/git/releases/download/v2.44.0.windows.1/MinGit-2.44.0-64-bit.zip"
    try {
        Download-ZipWithProgress -Url $minGitUrl -OutZip $minGitZip -ExtractDir $gitToolsDir
        $env:PATH = "$gitToolsDir\cmd;$env:PATH"
        Write-Success "Tasinabilir Git basariyla kuruldu."
    } catch {
        Write-Err "MinGit indirilemedi: $_"
        Write-Host "Lutfen https://git-scm.com adresinden Git kurup tekrar deneyin." -ForegroundColor Yellow
        pause
        exit 1
    }
} else {
    Write-Success "Git zaten sistemde mevcut: $((Get-Command git).Source)"
}

# 3. GitHub Reposunu Cekme / Guncelleme
Write-Host ""
Write-Step "2/5" "En Guncel MoneyPrinterTurboMax Kodlari GitHub'dan Cekiliyor..."
$repoUrl = "https://github.com/chwilix/MoneyPrinterTurbo-Rework.git"
Set-Location $InstallDir

if (Test-Path (Join-Path $InstallDir ".git")) {
    Write-Info "Mevcut kurulum algilandi, guncellemeler aliniyor..."
    git pull origin main
    Write-Success "En son surum guncellendi."
} else {
    Write-Info "Kaynak kodlar indiriliyor ($repoUrl)..."
    git init
    git remote add origin $repoUrl
    git fetch --depth 1 origin main
    git checkout -f -B main origin/main
    git branch -u origin/main main
    if ($LASTEXITCODE -ne 0) {
        Write-Err "Kodlar alinamadi. Internet baglantinizi kontrol edin."
        pause
        exit 1
    }
    Write-Success "Kaynak kodlar basariyla indirildi."
}

# 4. Node.js LTS (OpenMontage / Remotion Motoru Icin)
Write-Host ""
Write-Step "3/5" "Node.js & Remotion Motoru Denetleniyor..."
$hasNode = (Get-Command node -ErrorAction SilentlyContinue) -ne $null
$hasNpm = (Get-Command npm -ErrorAction SilentlyContinue) -ne $null

if (-not $hasNode -or -not $hasNpm) {
    Write-Info "Sistemde Node.js bulunamadi. Tasinabilir Node.js LTS kuruluyor..."
    $nodeZip = Join-Path $env:TEMP "node_lts.zip"
    $nodeUrl = "https://nodejs.org/dist/v20.18.0/node-v20.18.0-win-x64.zip"
    $tempNodeExtract = Join-Path $env:TEMP "node_lts_extract"
    try {
        Download-ZipWithProgress -Url $nodeUrl -OutZip $nodeZip -ExtractDir $tempNodeExtract
        $extractedFolder = Get-ChildItem -Path $tempNodeExtract -Directory | Select-Object -First 1
        if (Test-Path $nodeToolsDir) { Remove-Item -Recurse -Force $nodeToolsDir -ErrorAction SilentlyContinue }
        Move-Item -Path $extractedFolder.FullName -Destination $nodeToolsDir -Force
        Remove-Item -Recurse -Force $tempNodeExtract -ErrorAction SilentlyContinue
        $env:PATH = "$nodeToolsDir;$env:PATH"
        Write-Success "Tasinabilir Node.js LTS (v20) basariyla kuruldu."
    } catch {
        Write-Err "Node.js indirilemedi: $_"
        Write-Host "Remotion motoru icin Node.js gereklidir (https://nodejs.org)." -ForegroundColor Yellow
    }
} else {
    Write-Success "Node.js sistemde mevcut: $((Get-Command node).Source)"
}

# Remotion Paketlerini Kurma
$remotionDir = Join-Path $InstallDir "engines\remotion-composer"
if (Test-Path (Join-Path $remotionDir "package.json")) {
    Write-Info "Remotion OpenMontage bilesenleri yukleniyor (npm install)..."
    Set-Location $remotionDir
    & cmd.exe /c npm install --no-audit --no-fund
    Set-Location $InstallDir
    Write-Success "Remotion kurgu motoru paketleri basariyla hazirlandi."
}

# 5. Python 3.11 & Hizli Paket Yoneticisi (uv)
Write-Host ""
Write-Step "4/5" "Python 3.11 & Kutuphane Bagimliliklari Kuruluyor..."
$hasUv = (Get-Command uv -ErrorAction SilentlyContinue) -ne $null

if (-not $hasUv) {
    Write-Info "Ultra hizli paket yoneticisi (Astral uv) indiriliyor..."
    New-Item -ItemType Directory -Force -Path $uvToolsDir | Out-Null
    $uvZip = Join-Path $env:TEMP "uv.zip"
    $uvUrl = "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip"
    try {
        Download-ZipWithProgress -Url $uvUrl -OutZip $uvZip -ExtractDir $uvToolsDir
        $env:PATH = "$uvToolsDir;$env:PATH"
        Write-Success "uv paket yoneticisi hazirlandi."
    } catch {
        Write-Err "uv indirilemedi, powershell kurulum deneniyor..."
        powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    }
} else {
    Write-Success "uv paket yoneticisi mevcut: $((Get-Command uv).Source)"
}

# Izole Python 3.11 Kurulumu ve uv sync
Write-Info "Python 3.11 izole ortami denetleniyor..."
& uv python install 3.11
Write-Info "Tum Python kutuphaneleri senkronize ediliyor (uv sync)..."
& uv sync
if ($LASTEXITCODE -eq 0) {
    Write-Success "Tum Python bagimliliklari ve FFmpeg basariyla kuruldu."
} else {
    Write-Err "Python bagimliliklarinda bir uyari olustu. Kurulum devam ediyor..."
}

# 6. Yapilandirma ve Kısayollar
Write-Host ""
Write-Step "5/5" "Yapilandirma & Masaustu Kisayollari Olusturuluyor..."

$configTarget = Join-Path $InstallDir "config.toml"
$configExample = Join-Path $InstallDir "config.example.toml"
if (-not (Test-Path $configTarget) -and (Test-Path $configExample)) {
    Copy-Item $configExample $configTarget
    Write-Success "config.toml sablonu otomatik olusturuldu."
}

# Masaustu Kısayollari
Write-Host ""
$doCreateShortcuts = $true
if ($NoShortcuts) {
    $doCreateShortcuts = $false
    Write-Info "Masaustu kisayollari parametre ile atlandi (-NoShortcuts)."
} elseif ($NonInteractive) {
    $doCreateShortcuts = $true
} else {
    Write-Host "Masaustune baslatma kisayollari eklensin mi? (E/H - Varsayilan: E):" -ForegroundColor Cyan
    Write-Host "  (Test yapiyorsaniz 'H' yazarak mevcut masaustu simgelerinizi tamamen koruyabilirsiniz)" -ForegroundColor DarkGray
    $scAns = Read-Host "Seciminiz"
    if (-not [string]::IsNullOrWhiteSpace($scAns) -and $scAns.Trim().ToUpper() -eq "H") {
        $doCreateShortcuts = $false
    }
}

if ($doCreateShortcuts) {
    $desktopDir = [Environment]::GetFolderPath('Desktop')
    $wsh = New-Object -ComObject WScript.Shell

    $shortcuts = @(
        @{ Name = "Kanal Studyosu.lnk"; Target = "studio_ai.bat"; Desc = "Kanal Studyosu - Senaryo & Video Fabrikasi" },
        @{ Name = "MoneyPrinter WebUI.lnk"; Target = "webui.bat"; Desc = "MoneyPrinterTurboMax Web Arayuzu" },
        @{ Name = "Backlot Studio.lnk"; Target = "backlot.bat"; Desc = "Backlot Video Kutuphanesi" },
        @{ Name = "Codex Bridge.lnk"; Target = "codex_bridge.bat"; Desc = "Codex Yapay Zeka Koprusu" },
        @{ Name = "Programi Guncelle.lnk"; Target = "update.bat"; Desc = "MoneyPrinterTurboMax Otomatik Guncelleyici" }
    )

    foreach ($sc in $shortcuts) {
        $scPath = Join-Path $desktopDir $sc.Name
        $shortcut = $wsh.CreateShortcut($scPath)
        $shortcut.TargetPath = Join-Path $InstallDir $sc.Target
        $shortcut.WorkingDirectory = $InstallDir
        $shortcut.Description = $sc.Desc
        $shortcut.Save()
    }
    Write-Success "5 adet masaustu kisayolu basariyla olusturuldu."
} else {
    Write-Info "Masaustu kisayollari atlandi. Mevcut tum masaustu simgeleriniz KORUNDU."
}

# Kurulum Bitti
Write-Host ""
Write-Host "======================================================================" -ForegroundColor Green
Write-Host "             [TEBRIKLER] Kurulum Basariyla Tamamlandi!                " -ForegroundColor Yellow
Write-Host "======================================================================" -ForegroundColor Green
Write-Host ""
if ($doCreateShortcuts) {
    Write-Host "Masaustunuze su kisayollar eklendi:" -ForegroundColor White
    Write-Host "  1. Kanal Studyosu (Port 8505)" -ForegroundColor Cyan
    Write-Host "  2. MoneyPrinter WebUI (Port 8501)" -ForegroundColor Cyan
    Write-Host "  3. Backlot Studio (Port 8090)" -ForegroundColor Cyan
    Write-Host "  4. Codex Bridge (Port 8765)" -ForegroundColor Cyan
    Write-Host "  5. Programi Guncelle (Tek tikla en son GitHub surumune gecis)" -ForegroundColor Cyan
} else {
    Write-Host "Kurulum tamamlandi. Programi calistirmak icin:" -ForegroundColor White
    Write-Host "  Hedef klasor icindeki 'studio_ai.bat' veya 'webui.bat' dosyalarini kullanabilirsiniz." -ForegroundColor Cyan
}
Write-Host ""

if (-not $NonInteractive) {
    $launch = Read-Host "Kanal Studyosu simdi baslatilsin mi? (E/H - Enter: Evet)"
    if ([string]::IsNullOrWhiteSpace($launch) -or $launch.ToUpper() -eq "E") {
        Start-Process (Join-Path $InstallDir "studio_ai.bat")
    }
}
