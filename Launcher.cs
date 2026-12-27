using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class Launcher {
    [STAThread]
    static void Main() {
        string folder = AppDomain.CurrentDomain.BaseDirectory;
        try {
            string python = Environment.GetEnvironmentVariable("PLAYERK_PYTHONW");
            if (String.IsNullOrWhiteSpace(python)) {
                python = Path.Combine(folder, ".venv", "Scripts", "pythonw.exe");
                if (!File.Exists(python)) python = "pythonw.exe";
            }
            var start = new ProcessStartInfo(python, "-X utf8 player.pyw");
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            start.WorkingDirectory = folder;
            Process.Start(start);
        } catch (Exception e) {
            MessageBox.Show(e.Message, "PlayerK", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
