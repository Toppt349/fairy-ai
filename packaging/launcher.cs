// Fairy.exe: starts the Python that is packed beside it.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Fairy AI")]
[assembly: AssemblyProduct("Fairy AI")]
[assembly: AssemblyVersion("@VERSION@.0")]

static class Launcher
{
    [STAThread]
    static void Main()
    {
        string folder = AppDomain.CurrentDomain.BaseDirectory;
        var start = new ProcessStartInfo(Path.Combine(folder, @"runtime\pythonw.exe"), "-s -m fairy");
        start.WorkingDirectory = folder;
        start.UseShellExecute = false;
        // Another Python on this PC must not change which files Fairy loads.
        start.EnvironmentVariables.Remove("PYTHONHOME");
        start.EnvironmentVariables.Remove("PYTHONPATH");
        start.EnvironmentVariables["PYTHONUTF8"] = "1";
        try { Process.Start(start).Dispose(); }
        catch (Exception error)
        {
            MessageBox.Show("เปิด Fairy ไม่ได้ ลองติดตั้งใหม่อีกครั้ง\n\n" + error.Message, "Fairy AI");
        }
    }
}
