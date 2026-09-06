using System;
using System.Diagnostics;
using System.IO;
using System.Text;

namespace MoneyPrinterTurboMaxInstaller
{
    class Program
    {
        static void Main(string[] args)
        {
            try
            {
                Console.OutputEncoding = Encoding.UTF8;
                Console.InputEncoding = Encoding.UTF8;
                Console.Title = "MoneyPrinterTurboMax - Akıllı Kurulum Sihirbazı";

                string scriptContent = GetBootstrapScript();
                string tempPs1 = Path.Combine(Path.GetTempPath(), "mpt_setup_bootstrap.ps1");
                File.WriteAllText(tempPs1, scriptContent, new UTF8Encoding(false));

                string passArgs = args.Length > 0 ? " " + string.Join(" ", args) : "";
                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = "powershell.exe",
                    Arguments = "-NoProfile -ExecutionPolicy Bypass -File \"" + tempPs1 + "\"" + passArgs,
                    UseShellExecute = false,
                    CreateNoWindow = false
                };

                using (Process proc = Process.Start(psi))
                {
                    proc.WaitForExit();
                }

                try
                {
                    if (File.Exists(tempPs1))
                        File.Delete(tempPs1);
                }
                catch { }
            }
            catch (Exception ex)
            {
                Console.ForegroundColor = ConsoleColor.Red;
                Console.WriteLine("\n[KRİTİK HATA] Kurulum başlatılamadı: " + ex.Message);
                Console.ResetColor();
                Console.WriteLine("\nPencereyi kapatmak için herhangi bir tuşa basın...");
                Console.ReadKey();
            }
        }

        static string GetBootstrapScript()
        {
            // Eğer kurulum dosyası ile aynı klasörde setup_bootstrap.ps1 varsa onu kullan (geliştirici önceliği)
            string localScript = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "setup_bootstrap.ps1");
            if (File.Exists(localScript))
            {
                return File.ReadAllText(localScript, Encoding.UTF8);
            }

            string installerDirScript = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "installer", "setup_bootstrap.ps1");
            if (File.Exists(installerDirScript))
            {
                return File.ReadAllText(installerDirScript, Encoding.UTF8);
            }

            // Aksi halde GitHub'dan anlık olarak en son bootstrap scriptini çek
            try
            {
                using (var client = new System.Net.WebClient())
                {
                    client.Encoding = Encoding.UTF8;
                    System.Net.ServicePointManager.SecurityProtocol = System.Net.SecurityProtocolType.Tls12;
                    string remoteUrl = "https://raw.githubusercontent.com/chwilix/MoneyPrinterTurbo-Rework/main/installer/setup_bootstrap.ps1";
                    return client.DownloadString(remoteUrl);
                }
            }
            catch (Exception ex)
            {
                throw new Exception("GitHub üzerinden kurulum sihirbazı indirilemedi. Lütfen internet bağlantınızı kontrol edin: " + ex.Message);
            }
        }
    }
}
