using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

internal sealed class Desktop : Form
{
    readonly WebView2 view = new WebView2 { Dock = DockStyle.Fill, Visible = false };
    readonly Process service = new Process();
    readonly Label status = new Label {
        Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleCenter,
        ForeColor = Color.WhiteSmoke, Font = new Font("Segoe UI", 14),
        Text = "Music Discovery\n\nOpening your local library…"
    };
    bool started;

    [STAThread]
    static void Main()
    {
        bool first;
        using (var mutex = new Mutex(true, @"Local\MusicDiscoveryDesktop", out first))
        {
            Application.EnableVisualStyles();
            if (!first) { MessageBox.Show("Music Discovery is already open."); return; }
            Application.Run(new Desktop());
        }
    }

    Desktop()
    {
        Text = "Music Discovery";
        AutoScaleMode = AutoScaleMode.Dpi;
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(1200, 800);
        MinimumSize = new Size(820, 580);
        BackColor = Color.FromArgb(17, 20, 22);
        view.DefaultBackgroundColor = BackColor;
        Controls.Add(view);
        Controls.Add(status);
        Shown += Open;
    }

    async void Open(object sender, EventArgs args)
    {
        try
        {
            string dir = AppDomain.CurrentDomain.BaseDirectory;
            string data = Environment.GetEnvironmentVariable("MUSIC_DISCOVERY_DATA") ??
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MusicDiscovery");
            Directory.CreateDirectory(data);
            var info = new ProcessStartInfo(Path.Combine(dir, @"runtime\python.exe"), "-B -u -m music_discovery.desktop") {
                WorkingDirectory = dir, UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true
            };
            info.EnvironmentVariables["MUSIC_DISCOVERY_DATA"] = data;
            info.EnvironmentVariables["HF_HUB_CACHE"] = Path.Combine(data, "model");
            info.EnvironmentVariables["PATH"] = Path.Combine(dir, "tools") + ";" + Environment.SystemDirectory;
            service.StartInfo = info;
            service.EnableRaisingEvents = true;
            service.SynchronizingObject = this;
            service.Exited += (s, e) => {
                if (!IsDisposed && started) {
                    view.Visible = false;
                    status.Visible = true;
                    status.Text = "The local service stopped. Close and reopen Music Discovery.\nIf the problem persists, reinstall the app. Your index is stored separately.";
                }
            };
            started = service.Start();
            service.BeginErrorReadLine();
            var connection = service.StandardOutput.ReadLineAsync();
            var environment = await CoreWebView2Environment.CreateAsync(null, Path.Combine(data, "browser"));
            await view.EnsureCoreWebView2Async(environment);
            var line = await connection;
            if (line == null || IsDisposed) return;
            // Drain progress output so a long index cannot block on the pipe.
            var drain = service.StandardOutput.BaseStream.CopyToAsync(Stream.Null);
            string[] fields = line.Split(' ');
            string origin = fields[0] + "/";
            var core = view.CoreWebView2;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.AreDefaultContextMenusEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.IsZoomControlEnabled = false;
            core.NewWindowRequested += (s, e) => e.Handled = true;
            core.NavigationStarting += (s, e) => e.Cancel = !e.Uri.StartsWith(origin, StringComparison.Ordinal);
            core.AddWebResourceRequestedFilter(origin + "*", CoreWebView2WebResourceContext.All);
            core.WebResourceRequested += (s, e) => {
                if (e.Request.Uri.StartsWith(origin, StringComparison.Ordinal))
                    e.Request.Headers.SetHeader("X-Discovery-Session", fields[1]);
            };
            core.WebMessageReceived += (s, e) => {
                if (e.Source != origin || e.TryGetWebMessageAsString() != "folder") return;
                using (var picker = new FolderBrowserDialog { Description = "Choose a local music folder", ShowNewFolderButton = false }) {
                    if (picker.ShowDialog(this) == DialogResult.OK) core.PostWebMessageAsString(picker.SelectedPath);
                }
            };
            core.NavigationCompleted += (s, e) => {
                if (!e.IsSuccess) { status.Text = "Could not open the library. Close and reopen Music Discovery."; return; }
                status.Visible = false;
                view.Visible = true;
                view.Focus();
            };
            core.Navigate(origin);
        }
        catch (WebView2RuntimeNotFoundException) {
            status.Text = "Microsoft Edge WebView2 Runtime is missing.\nInstall the Evergreen Runtime from Microsoft and reopen Music Discovery.";
        }
        catch (Exception error) {
            if (!IsDisposed) status.Text = "Music Discovery could not start.\n" + error.Message;
        }
    }

    protected override void OnFormClosed(FormClosedEventArgs e)
    {
        if (started && !service.HasExited) {
            started = false;
            service.StandardInput.Close();
            if (!service.WaitForExit(3000) && !service.HasExited) service.Kill();
        }
        service.Dispose();
        base.OnFormClosed(e);
    }
}
