using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace MoneyPrinterTurboMaxInstaller
{
    public class SetupWizardForm : Form
    {
        private Panel headerPanel;
        private Label lblHeaderTitle;
        private Label lblHeaderSubtitle;
        private Panel footerPanel;
        private Button btnBack;
        private Button btnNext;
        private Button btnCancel;
        private Panel bodyPanel;

        // Sayfa 1: Hoş Geldiniz
        private Panel pageWelcome;
        private Label lblWelcomeTitle;
        private Label lblWelcomeText;

        // Sayfa 2: Dizin Seçimi & Ayarlar
        private Panel pageSettings;
        private Label lblSettingsTitle;
        private Label lblDirPrompt;
        private TextBox txtInstallDir;
        private Button btnBrowse;
        private CheckBox chkCreateShortcuts;
        private Label lblDiskSpace;

        // Sayfa 3: Kurulum İlerlemesi
        private Panel pageProgress;
        private Label lblProgressTitle;
        private Label lblStatusText;
        private ProgressBar progressBar;
        private Button btnToggleLog;
        private TextBox txtLog;

        // Sayfa 4: Tamamlandı
        private Panel pageFinish;
        private Label lblFinishTitle;
        private Label lblFinishText;
        private CheckBox chkLaunchApp;

        private int currentStep = 0; // 0: Hoş Geldin, 1: Ayarlar, 2: İlerleme, 3: Bitiş
        private Thread workerThread;
        private Process currentProcess;
        private bool isFinishedSuccess = false;

        [STAThread]
        public static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new SetupWizardForm());
        }

        public SetupWizardForm()
        {
            InitializeComponent();
            ShowStep(0);
        }

        private void InitializeComponent()
        {
            this.Text = "MoneyPrinter Turbo Max - Kurulum Sihirbazı";
            this.Size = new Size(680, 500);
            this.StartPosition = FormStartPosition.CenterScreen;
            this.FormBorderStyle = FormBorderStyle.FixedDialog;
            this.MaximizeBox = false;
            this.Font = new Font("Segoe UI", 9F, FontStyle.Regular, GraphicsUnit.Point);
            this.BackColor = Color.FromArgb(248, 250, 252);

            // Başlık Çubuğu İkonu (varsa)
            try
            {
                string iconPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "installer", "app.ico");
                if (!File.Exists(iconPath))
                    iconPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "app.ico");
                if (File.Exists(iconPath))
                    this.Icon = new Icon(iconPath);
            }
            catch { }

            // 1. Üst Başlık Paneli (Modern Koyu Tasarım)
            headerPanel = new Panel();
            headerPanel.Dock = DockStyle.Top;
            headerPanel.Height = 75;
            headerPanel.BackColor = Color.FromArgb(15, 23, 42); // Slate-900

            lblHeaderTitle = new Label();
            lblHeaderTitle.Text = "MoneyPrinter Turbo Max";
            lblHeaderTitle.Font = new Font("Segoe UI", 13F, FontStyle.Bold, GraphicsUnit.Point);
            lblHeaderTitle.ForeColor = Color.FromArgb(248, 250, 252);
            lblHeaderTitle.Location = new Point(25, 14);
            lblHeaderTitle.AutoSize = true;

            lblHeaderSubtitle = new Label();
            lblHeaderSubtitle.Text = "Yapay Zeka Destekli Otomatik Video Fabrikası • Kurulum Sihirbazı";
            lblHeaderSubtitle.Font = new Font("Segoe UI", 8.5F, FontStyle.Regular, GraphicsUnit.Point);
            lblHeaderSubtitle.ForeColor = Color.FromArgb(148, 163, 184); // Slate-400
            lblHeaderSubtitle.Location = new Point(26, 42);
            lblHeaderSubtitle.AutoSize = true;

            headerPanel.Controls.Add(lblHeaderTitle);
            headerPanel.Controls.Add(lblHeaderSubtitle);

            // 2. Alt Buton Paneli
            footerPanel = new Panel();
            footerPanel.Dock = DockStyle.Bottom;
            footerPanel.Height = 60;
            footerPanel.BackColor = Color.FromArgb(241, 245, 249); // Slate-100
            footerPanel.Paint += (s, e) =>
            {
                e.Graphics.DrawLine(new Pen(Color.FromArgb(226, 232, 240)), 0, 0, footerPanel.Width, 0);
            };

            btnBack = new Button();
            btnBack.Text = "< Geri";
            btnBack.Size = new Size(85, 32);
            btnBack.Location = new Point(380, 14);
            btnBack.UseVisualStyleBackColor = true;
            btnBack.Click += BtnBack_Click;

            btnNext = new Button();
            btnNext.Text = "İleri >";
            btnNext.Size = new Size(105, 32);
            btnNext.Location = new Point(475, 14);
            btnNext.BackColor = Color.FromArgb(37, 99, 235); // Blue-600
            btnNext.ForeColor = Color.White;
            btnNext.FlatStyle = FlatStyle.Flat;
            btnNext.FlatAppearance.BorderSize = 0;
            btnNext.Click += BtnNext_Click;

            btnCancel = new Button();
            btnCancel.Text = "İptal";
            btnCancel.Size = new Size(80, 32);
            btnCancel.Location = new Point(590, 14);
            btnCancel.UseVisualStyleBackColor = true;
            btnCancel.Click += BtnCancel_Click;

            footerPanel.Controls.Add(btnBack);
            footerPanel.Controls.Add(btnNext);
            footerPanel.Controls.Add(btnCancel);

            // 3. Gövde Paneli
            bodyPanel = new Panel();
            bodyPanel.Dock = DockStyle.Fill;
            bodyPanel.BackColor = Color.White;

            BuildPageWelcome();
            BuildPageSettings();
            BuildPageProgress();
            BuildPageFinish();

            this.Controls.Add(bodyPanel);
            this.Controls.Add(headerPanel);
            this.Controls.Add(footerPanel);

            this.FormClosing += SetupWizardForm_FormClosing;
        }

        private void BuildPageWelcome()
        {
            pageWelcome = new Panel();
            pageWelcome.Dock = DockStyle.Fill;

            lblWelcomeTitle = new Label();
            lblWelcomeTitle.Text = "MoneyPrinter Turbo Max Kurulumuna Hoş Geldiniz";
            lblWelcomeTitle.Font = new Font("Segoe UI", 12F, FontStyle.Bold, GraphicsUnit.Point);
            lblWelcomeTitle.ForeColor = Color.FromArgb(15, 23, 42);
            lblWelcomeTitle.Location = new Point(35, 25);
            lblWelcomeTitle.AutoSize = true;

            lblWelcomeText = new Label();
            lblWelcomeText.Text = "Bu sihirbaz, MoneyPrinter Turbo Max'i ve çalışması için gereken tüm sistem " +
                                  "bileşenlerini bilgisayarınıza tam otomatik olarak kuracaktır.\n\n" +
                                  "Kurulacak Temel Bileşenler:\n" +
                                  "  • MoneyPrinter Turbo Max (En Güncel Sürüm)\n" +
                                  "  • Kanal Stüdyosu (Senaryo, Yönetmen & Video Arayüzü)\n" +
                                  "  • Python 3.11 ve Astral uv Paket Yöneticisi\n" +
                                  "  • Node.js LTS ve Remotion Kurgu Motoru (OpenMontage)\n" +
                                  "  • FFmpeg Görüntü & Ses Kodlama Araçları\n\n" +
                                  "Kuruluma başlamak için 'İleri' butonuna tıklayın.";
            lblWelcomeText.Font = new Font("Segoe UI", 9.5F, FontStyle.Regular, GraphicsUnit.Point);
            lblWelcomeText.ForeColor = Color.FromArgb(51, 65, 85);
            lblWelcomeText.Location = new Point(35, 65);
            lblWelcomeText.Size = new Size(590, 220);

            pageWelcome.Controls.Add(lblWelcomeTitle);
            pageWelcome.Controls.Add(lblWelcomeText);
            bodyPanel.Controls.Add(pageWelcome);
        }

        private void BuildPageSettings()
        {
            pageSettings = new Panel();
            pageSettings.Dock = DockStyle.Fill;
            pageSettings.Visible = false;

            lblSettingsTitle = new Label();
            lblSettingsTitle.Text = "Kurulum Konumu ve Seçenekler";
            lblSettingsTitle.Font = new Font("Segoe UI", 12F, FontStyle.Bold, GraphicsUnit.Point);
            lblSettingsTitle.ForeColor = Color.FromArgb(15, 23, 42);
            lblSettingsTitle.Location = new Point(35, 25);
            lblSettingsTitle.AutoSize = true;

            lblDirPrompt = new Label();
            lblDirPrompt.Text = "Lütfen uygulamanın kurulacağı hedef klasörü belirleyin:";
            lblDirPrompt.Location = new Point(35, 65);
            lblDirPrompt.AutoSize = true;

            txtInstallDir = new TextBox();
            txtInstallDir.Text = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "MoneyPrinterTurboMax");
            txtInstallDir.Location = new Point(35, 90);
            txtInstallDir.Size = new Size(480, 26);
            txtInstallDir.Font = new Font("Segoe UI", 9F, FontStyle.Regular, GraphicsUnit.Point);

            btnBrowse = new Button();
            btnBrowse.Text = "Gözat...";
            btnBrowse.Location = new Point(525, 88);
            btnBrowse.Size = new Size(85, 28);
            btnBrowse.UseVisualStyleBackColor = true;
            btnBrowse.Click += (s, e) =>
            {
                using (FolderBrowserDialog fbd = new FolderBrowserDialog())
                {
                    fbd.Description = "MoneyPrinter Turbo Max Kurulum Klasörünü Seçin";
                    fbd.SelectedPath = txtInstallDir.Text;
                    if (fbd.ShowDialog(this) == DialogResult.OK)
                    {
                        txtInstallDir.Text = fbd.SelectedPath;
                    }
                }
            };

            chkCreateShortcuts = new CheckBox();
            chkCreateShortcuts.Text = "Masaüstüne başlatma kısayolları oluşturulsun (Kanal Stüdyosu, WebUI, Backlot vb.)";
            chkCreateShortcuts.Location = new Point(35, 140);
            chkCreateShortcuts.Size = new Size(570, 25);
            chkCreateShortcuts.Checked = true;

            lblDiskSpace = new Label();
            lblDiskSpace.Text = "Gereken Boş Disk Alanı: Yaklaşık 1.5 GB\n" +
                                "Not: Sisteminizde Python, Node.js veya Git mevcutsa otomatik algılanır ve tekrar indirilmez.";
            lblDiskSpace.Font = new Font("Segoe UI", 8.5F, FontStyle.Regular, GraphicsUnit.Point);
            lblDiskSpace.ForeColor = Color.FromArgb(100, 116, 139);
            lblDiskSpace.Location = new Point(35, 185);
            lblDiskSpace.Size = new Size(570, 45);

            pageSettings.Controls.Add(lblSettingsTitle);
            pageSettings.Controls.Add(lblDirPrompt);
            pageSettings.Controls.Add(txtInstallDir);
            pageSettings.Controls.Add(btnBrowse);
            pageSettings.Controls.Add(chkCreateShortcuts);
            pageSettings.Controls.Add(lblDiskSpace);

            bodyPanel.Controls.Add(pageSettings);
        }

        private void BuildPageProgress()
        {
            pageProgress = new Panel();
            pageProgress.Dock = DockStyle.Fill;
            pageProgress.Visible = false;

            lblProgressTitle = new Label();
            lblProgressTitle.Text = "Bileşenler Kuruluyor...";
            lblProgressTitle.Font = new Font("Segoe UI", 12F, FontStyle.Bold, GraphicsUnit.Point);
            lblProgressTitle.ForeColor = Color.FromArgb(15, 23, 42);
            lblProgressTitle.Location = new Point(35, 20);
            lblProgressTitle.AutoSize = true;

            lblStatusText = new Label();
            lblStatusText.Text = "Kurulum başlatılıyor, lütfen bekleyin...";
            lblStatusText.Font = new Font("Segoe UI", 9F, FontStyle.Regular, GraphicsUnit.Point);
            lblStatusText.ForeColor = Color.FromArgb(37, 99, 235);
            lblStatusText.Location = new Point(35, 52);
            lblStatusText.Size = new Size(590, 20);

            progressBar = new ProgressBar();
            progressBar.Location = new Point(35, 78);
            progressBar.Size = new Size(580, 22);
            progressBar.Style = ProgressBarStyle.Continuous;
            progressBar.Value = 5;

            btnToggleLog = new Button();
            btnToggleLog.Text = "Ayrıntıları Göster ▼";
            btnToggleLog.Location = new Point(35, 110);
            btnToggleLog.Size = new Size(130, 26);
            btnToggleLog.UseVisualStyleBackColor = true;
            btnToggleLog.Click += (s, e) =>
            {
                txtLog.Visible = !txtLog.Visible;
                btnToggleLog.Text = txtLog.Visible ? "Ayrıntıları Gizle ▲" : "Ayrıntıları Göster ▼";
            };

            txtLog = new TextBox();
            txtLog.Location = new Point(35, 142);
            txtLog.Size = new Size(580, 160);
            txtLog.Multiline = true;
            txtLog.ReadOnly = true;
            txtLog.ScrollBars = ScrollBars.Vertical;
            txtLog.BackColor = Color.FromArgb(15, 23, 42);
            txtLog.ForeColor = Color.FromArgb(226, 232, 240);
            txtLog.Font = new Font("Consolas", 8F, FontStyle.Regular, GraphicsUnit.Point);
            txtLog.Visible = true;

            pageProgress.Controls.Add(lblProgressTitle);
            pageProgress.Controls.Add(lblStatusText);
            pageProgress.Controls.Add(progressBar);
            pageProgress.Controls.Add(btnToggleLog);
            pageProgress.Controls.Add(txtLog);

            bodyPanel.Controls.Add(pageProgress);
        }

        private void BuildPageFinish()
        {
            pageFinish = new Panel();
            pageFinish.Dock = DockStyle.Fill;
            pageFinish.Visible = false;

            lblFinishTitle = new Label();
            lblFinishTitle.Text = "Kurulum Başarıyla Tamamlandı!";
            lblFinishTitle.Font = new Font("Segoe UI", 13F, FontStyle.Bold, GraphicsUnit.Point);
            lblFinishTitle.ForeColor = Color.FromArgb(22, 163, 74); // Green-600
            lblFinishTitle.Location = new Point(35, 30);
            lblFinishTitle.AutoSize = true;

            lblFinishText = new Label();
            lblFinishText.Text = "MoneyPrinter Turbo Max bilgisayarınıza başarıyla kuruldu.\n\n" +
                                "Tüm yapay zeka modülleri, ses motorları, Remotion kurgu araçları ve " +
                                "yönetmen paneli kullanıma hazır durumdadır.\n\n" +
                                "Programı başlatmak için aşağıdaki seçeneği işaretleyip 'Bitir' butonuna tıklayabilirsiniz.";
            lblFinishText.Font = new Font("Segoe UI", 9.5F, FontStyle.Regular, GraphicsUnit.Point);
            lblFinishText.ForeColor = Color.FromArgb(51, 65, 85);
            lblFinishText.Location = new Point(35, 75);
            lblFinishText.Size = new Size(590, 140);

            chkLaunchApp = new CheckBox();
            chkLaunchApp.Text = "Kanal Stüdyosu'nu şimdi başlat (studio_ai.bat)";
            chkLaunchApp.Font = new Font("Segoe UI", 9.5F, FontStyle.Bold, GraphicsUnit.Point);
            chkLaunchApp.Location = new Point(35, 220);
            chkLaunchApp.Size = new Size(550, 25);
            chkLaunchApp.Checked = true;

            pageFinish.Controls.Add(lblFinishTitle);
            pageFinish.Controls.Add(lblFinishText);
            pageFinish.Controls.Add(chkLaunchApp);

            bodyPanel.Controls.Add(pageFinish);
        }

        private void ShowStep(int step)
        {
            currentStep = step;
            pageWelcome.Visible = (step == 0);
            pageSettings.Visible = (step == 1);
            pageProgress.Visible = (step == 2);
            pageFinish.Visible = (step == 3);

            if (step == 0)
            {
                btnBack.Enabled = false;
                btnNext.Text = "İleri >";
                btnNext.BackColor = Color.FromArgb(37, 99, 235);
                btnNext.Visible = true;
                btnCancel.Text = "İptal";
            }
            else if (step == 1)
            {
                btnBack.Enabled = true;
                btnNext.Text = "Kurulumu Başlat";
                btnNext.BackColor = Color.FromArgb(22, 163, 74); // Green
                btnNext.Visible = true;
                btnCancel.Text = "İptal";
            }
            else if (step == 2)
            {
                btnBack.Enabled = false;
                btnNext.Visible = false;
                btnCancel.Enabled = true;
                btnCancel.Text = "İptal";
                StartInstallation();
            }
            else if (step == 3)
            {
                btnBack.Visible = false;
                btnCancel.Visible = false;
                btnNext.Visible = true;
                btnNext.Text = "Bitir";
                btnNext.BackColor = Color.FromArgb(37, 99, 235);
                btnNext.Size = new Size(110, 32);
                btnNext.Location = new Point(540, 14);
            }
        }

        private void BtnBack_Click(object sender, EventArgs e)
        {
            if (currentStep > 0 && currentStep != 2)
            {
                ShowStep(currentStep - 1);
            }
        }

        private void BtnNext_Click(object sender, EventArgs e)
        {
            if (currentStep == 0)
            {
                ShowStep(1);
            }
            else if (currentStep == 1)
            {
                if (string.IsNullOrEmpty(txtInstallDir.Text.Trim()))
                {
                    MessageBox.Show(this, "Lütfen geçerli bir kurulum klasörü seçin.", "Uyarı", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return;
                }
                ShowStep(2);
            }
            else if (currentStep == 3)
            {
                if (chkLaunchApp.Checked)
                {
                    try
                    {
                        string targetBat = Path.Combine(txtInstallDir.Text.Trim(), "studio_ai.bat");
                        if (File.Exists(targetBat))
                        {
                            ProcessStartInfo psi = new ProcessStartInfo
                            {
                                FileName = targetBat,
                                WorkingDirectory = txtInstallDir.Text.Trim(),
                                UseShellExecute = true
                            };
                            Process.Start(psi);
                        }
                    }
                    catch (Exception ex)
                    {
                        MessageBox.Show(this, "Uygulama başlatılamadı: " + ex.Message, "Hata", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    }
                }
                this.Close();
            }
        }

        private void BtnCancel_Click(object sender, EventArgs e)
        {
            if (currentStep == 2 && !isFinishedSuccess)
            {
                if (MessageBox.Show(this, "Kurulum devam ediyor. İptal etmek istediğinizden emin misiniz?", "Kurulumu İptal Et", MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes)
                {
                    KillInstallation();
                    this.Close();
                }
            }
            else
            {
                this.Close();
            }
        }

        private void SetupWizardForm_FormClosing(object sender, FormClosingEventArgs e)
        {
            if (currentStep == 2 && !isFinishedSuccess)
            {
                KillInstallation();
            }
        }

        private void KillInstallation()
        {
            try
            {
                if (currentProcess != null && !currentProcess.HasExited)
                {
                    currentProcess.Kill();
                }
            }
            catch { }

            try
            {
                if (workerThread != null && workerThread.IsAlive)
                {
                    workerThread.Abort();
                }
            }
            catch { }
        }

        private void StartInstallation()
        {
            string installDir = txtInstallDir.Text.Trim();
            bool makeShortcuts = chkCreateShortcuts.Checked;

            workerThread = new Thread(() =>
            {
                try
                {
                    AppendLog("[SİHİRBAZ] Kurulum hazırlıkları başlatılıyor...");
                    UpdateProgress(5, "Kurulum scripti hazırlanıyor...");

                    string scriptContent = GetBootstrapScript();
                    string tempPs1 = Path.Combine(Path.GetTempPath(), "mpt_setup_wizard_" + Guid.NewGuid().ToString("N") + ".ps1");
                    File.WriteAllText(tempPs1, scriptContent, new UTF8Encoding(false));

                    string args = string.Format("-NoProfile -ExecutionPolicy Bypass -File \"{0}\" -InstallDir \"{1}\"{2} -NonInteractive",
                        tempPs1,
                        installDir,
                        makeShortcuts ? "" : " -NoShortcuts");

                    AppendLog("[SİHİRBAZ] Hedef Dizin: " + installDir);
                    AppendLog("[SİHİRBAZ] Masaüstü Kısayolları: " + (makeShortcuts ? "Evet" : "Hayır"));

                    ProcessStartInfo psi = new ProcessStartInfo
                    {
                        FileName = "powershell.exe",
                        Arguments = args,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                        RedirectStandardOutput = true,
                        RedirectStandardError = true,
                        StandardOutputEncoding = Encoding.UTF8,
                        StandardErrorEncoding = Encoding.UTF8
                    };

                    currentProcess = new Process();
                    currentProcess.StartInfo = psi;

                    currentProcess.OutputDataReceived += (s, e) =>
                    {
                        if (!string.IsNullOrEmpty(e.Data))
                        {
                            string line = e.Data;
                            AppendLog(line);

                            // İlerleme yüzdesi ve durum tespiti
                            if (line.Contains("[1/5]"))
                                UpdateProgress(15, "Git versiyon kontrol sistemi denetleniyor...");
                            else if (line.Contains("[2/5]"))
                                UpdateProgress(35, "En güncel kaynak kodlar GitHub'dan indiriliyor...");
                            else if (line.Contains("[3/5]"))
                                UpdateProgress(55, "Node.js & Remotion kurgu motoru hazırlanıyor...");
                            else if (line.Contains("[4/5]"))
                                UpdateProgress(75, "Python 3.11 ve yapay zeka bağımlılıkları kuruluyor (uv sync)...");
                            else if (line.Contains("[5/5]"))
                                UpdateProgress(90, "Yapılandırma ve masaüstü kısayolları hazırlanıyor...");
                            else if (line.Contains("[TEBRIKLER]") || line.Contains("Tamamlandi"))
                                UpdateProgress(100, "Kurulum tamamlandı!");
                        }
                    };

                    currentProcess.ErrorDataReceived += (s, e) =>
                    {
                        if (!string.IsNullOrEmpty(e.Data))
                        {
                            string text = e.Data.Trim();
                            if (text.StartsWith("+") || text.StartsWith("Audited") || text.StartsWith("Added") || text.StartsWith("Resolved") || text.StartsWith("Prepared") || text.StartsWith("Installed") || text.StartsWith("Cloning") || text.StartsWith("Updating"))
                            {
                                AppendLog("  [YÜKLENDİ] " + text);
                            }
                            else if (text.IndexOf("error", StringComparison.OrdinalIgnoreCase) >= 0 || text.IndexOf("hata", StringComparison.OrdinalIgnoreCase) >= 0 || text.IndexOf("fatal", StringComparison.OrdinalIgnoreCase) >= 0)
                            {
                                AppendLog("[HATA] " + text);
                            }
                            else
                            {
                                AppendLog("  " + text);
                            }
                        }
                    };

                    currentProcess.Start();
                    currentProcess.BeginOutputReadLine();
                    currentProcess.BeginErrorReadLine();
                    currentProcess.WaitForExit();

                    int exitCode = currentProcess.ExitCode;

                    try
                    {
                        if (File.Exists(tempPs1)) File.Delete(tempPs1);
                    }
                    catch { }

                    if (exitCode == 0)
                    {
                        isFinishedSuccess = true;
                        this.Invoke((Action)(() =>
                        {
                            UpdateProgress(100, "Tebrikler! Kurulum başarıyla tamamlandı.");
                            ShowStep(3);
                        }));
                    }
                    else
                    {
                        this.Invoke((Action)(() =>
                        {
                            lblStatusText.Text = "Kurulum sırasında bir sorun oluştu (Çıkış Kodu: " + exitCode + ")";
                            lblStatusText.ForeColor = Color.Red;
                            btnCancel.Text = "Kapat";
                            btnCancel.Enabled = true;
                            MessageBox.Show(this, "Kurulum tamamlanamadı. Lütfen ayrıntılar kutusundaki logları inceleyin.", "Hata", MessageBoxButtons.OK, MessageBoxIcon.Error);
                        }));
                    }
                }
                catch (ThreadAbortException)
                {
                    // Kullanıcı iptal etti
                }
                catch (Exception ex)
                {
                    this.Invoke((Action)(() =>
                    {
                        lblStatusText.Text = "Beklenmeyen hata: " + ex.Message;
                        lblStatusText.ForeColor = Color.Red;
                        btnCancel.Text = "Kapat";
                        btnCancel.Enabled = true;
                        MessageBox.Show(this, "Kurulum hatası: " + ex.Message, "Kritik Hata", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    }));
                }
            });

            workerThread.IsBackground = true;
            workerThread.Start();
        }

        private void AppendLog(string line)
        {
            if (this.IsDisposed) return;
            try
            {
                this.BeginInvoke((Action)(() =>
                {
                    if (txtLog != null && !txtLog.IsDisposed)
                    {
                        txtLog.AppendText(line + Environment.NewLine);
                    }
                }));
            }
            catch { }
        }

        private void UpdateProgress(int val, string status)
        {
            if (this.IsDisposed) return;
            try
            {
                this.BeginInvoke((Action)(() =>
                {
                    if (progressBar != null && !progressBar.IsDisposed)
                    {
                        if (val >= 0 && val <= 100) progressBar.Value = val;
                    }
                    if (lblStatusText != null && !lblStatusText.IsDisposed)
                    {
                        lblStatusText.Text = status;
                    }
                }));
            }
            catch { }
        }

        private static string GetBootstrapScript()
        {
            // 1. EXE içine gömülü (Embedded Resource) scripti oku (Sıfır internet bağımlılığı, %100 garantili)
            try
            {
                var assembly = System.Reflection.Assembly.GetExecutingAssembly();
                using (var stream = assembly.GetManifestResourceStream("setup_bootstrap.ps1"))
                {
                    if (stream != null)
                    {
                        using (var reader = new StreamReader(stream, Encoding.UTF8))
                        {
                            string content = reader.ReadToEnd();
                            if (!string.IsNullOrEmpty(content))
                                return content;
                        }
                    }
                }
            }
            catch { }

            // 2. Geliştirici ortamı: Yanındaki dosyadan oku
            string localScript = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "setup_bootstrap.ps1");
            if (File.Exists(localScript))
                return File.ReadAllText(localScript, Encoding.UTF8);

            string installerDirScript = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "installer", "setup_bootstrap.ps1");
            if (File.Exists(installerDirScript))
                return File.ReadAllText(installerDirScript, Encoding.UTF8);

            // 3. Uzak sunucu (Fallback)
            try
            {
                using (var client = new WebClient())
                {
                    client.Encoding = Encoding.UTF8;
                    ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
                    string remoteUrl = "https://raw.githubusercontent.com/chwilix/MoneyPrinterTurbo-Rework/main/installer/setup_bootstrap.ps1";
                    return client.DownloadString(remoteUrl);
                }
            }
            catch (Exception ex)
            {
                throw new Exception("Kurulum scripti bulunamadı: " + ex.Message);
            }
        }
    }
}
