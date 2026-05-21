using System.Diagnostics;
using System.Net.Http;
using System.Net.Sockets;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace RideFitLauncher;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        ApplicationConfiguration.Initialize();
        Application.Run(new LauncherForm());
    }
}

internal sealed class LauncherForm : Form
{
    private const int BackendPort = 8000;
    private const int FrontendPort = 3000;
    private const string FrontendUrl = "http://127.0.0.1:3000";
    private const string BackendHealthUrl = "http://127.0.0.1:8000/health";

    private readonly TextBox _logBox = new();
    private readonly Label _statusLabel = new();
    private readonly Label _subtitleLabel = new();
    private readonly Panel _contentHost = new();
    private readonly Panel _loadingPanel = new();
    private readonly Button _refreshButton = new();
    private readonly Button _restartButton = new();
    private readonly Button _stopButton = new();
    private readonly Button _logButton = new();
    private readonly string _projectRoot;
    private readonly string? _portableRoot;
    private readonly string _logDirectory;
    private readonly string _launcherLogPath;
    private Process? _backendProcess;
    private Process? _frontendProcess;
    private WebView2? _webView;
    private bool _backendOwned;
    private bool _frontendOwned;

    public LauncherForm()
    {
        Text = "RideFit AI";
        MinimumSize = new Size(1180, 760);
        Size = new Size(1360, 860);
        StartPosition = FormStartPosition.CenterScreen;
        Font = new Font("Microsoft YaHei UI", 9F, FontStyle.Regular, GraphicsUnit.Point);

        (_projectRoot, _portableRoot) = LocateProjectRoot();
        _logDirectory = Path.Combine(_portableRoot ?? _projectRoot, "logs");
        _launcherLogPath = Path.Combine(_logDirectory, "ridefit-launcher.log");

        Directory.CreateDirectory(_logDirectory);
        BuildUi();

        Shown += async (_, _) => await StartRideFitAsync();
        FormClosing += (_, _) => StopOwnedProcesses();
    }

    private void BuildUi()
    {
        BackColor = Color.FromArgb(245, 247, 247);

        var root = new TableLayoutPanel
        {
            Dock = DockStyle.Fill,
            Padding = new Padding(0),
            ColumnCount = 1,
            RowCount = 3,
        };
        root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        root.RowStyles.Add(new RowStyle(SizeType.AutoSize));

        var topBar = new TableLayoutPanel
        {
            Dock = DockStyle.Fill,
            BackColor = Color.White,
            ColumnCount = 2,
            RowCount = 1,
            Padding = new Padding(18, 14, 18, 12),
        };
        topBar.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        topBar.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));

        var heading = new FlowLayoutPanel
        {
            AutoSize = true,
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.TopDown,
            WrapContents = false,
            Margin = new Padding(0),
        };

        var title = new Label
        {
            AutoSize = true,
            Font = new Font(Font.FontFamily, 16F, FontStyle.Bold),
            Text = "RideFit AI 骑姿分析工作台",
            ForeColor = Color.FromArgb(23, 32, 28),
            Margin = new Padding(0, 0, 0, 2),
        };

        _subtitleLabel.AutoSize = true;
        _subtitleLabel.ForeColor = Color.FromArgb(78, 95, 89);
        _subtitleLabel.Text = "桌面版会在本窗口内运行分析工作台。";
        _subtitleLabel.Margin = new Padding(0);

        _statusLabel.AutoSize = true;
        _statusLabel.Font = new Font(Font.FontFamily, 10F, FontStyle.Bold);
        _statusLabel.ForeColor = Color.FromArgb(23, 107, 85);
        _statusLabel.Text = "准备启动...";
        _statusLabel.Margin = new Padding(0, 4, 0, 0);

        heading.Controls.Add(title);
        heading.Controls.Add(_subtitleLabel);
        heading.Controls.Add(_statusLabel);

        var actions = new FlowLayoutPanel
        {
            AutoSize = true,
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.LeftToRight,
            WrapContents = false,
            Margin = new Padding(0),
        };

        ConfigureButton(_refreshButton, "刷新", (_, _) => ReloadWorkspace());
        ConfigureButton(_restartButton, "重启", async (_, _) => await RestartAsync());
        ConfigureButton(_logButton, "日志", (_, _) => ToggleLogs());
        ConfigureButton(_stopButton, "停止", (_, _) => StopOwnedProcesses());

        _refreshButton.Enabled = false;
        actions.Controls.Add(_refreshButton);
        actions.Controls.Add(_restartButton);
        actions.Controls.Add(_logButton);
        actions.Controls.Add(_stopButton);

        topBar.Controls.Add(heading, 0, 0);
        topBar.Controls.Add(actions, 1, 0);

        _contentHost.Dock = DockStyle.Fill;
        _contentHost.BackColor = Color.FromArgb(245, 247, 247);
        _contentHost.Padding = new Padding(0);

        _loadingPanel.Dock = DockStyle.Fill;
        _loadingPanel.BackColor = Color.FromArgb(245, 247, 247);
        var loadingLayout = new TableLayoutPanel
        {
            Dock = DockStyle.Fill,
            ColumnCount = 1,
            RowCount = 3,
        };
        loadingLayout.RowStyles.Add(new RowStyle(SizeType.Percent, 50));
        loadingLayout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        loadingLayout.RowStyles.Add(new RowStyle(SizeType.Percent, 50));

        var loadingCard = new TableLayoutPanel
        {
            AutoSize = true,
            Anchor = AnchorStyles.None,
            BackColor = Color.White,
            Padding = new Padding(30),
            ColumnCount = 1,
            RowCount = 3,
        };
        loadingCard.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        loadingCard.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        loadingCard.RowStyles.Add(new RowStyle(SizeType.AutoSize));

        var loadingTitle = new Label
        {
            AutoSize = true,
            Font = new Font(Font.FontFamily, 24F, FontStyle.Bold),
            ForeColor = Color.FromArgb(23, 32, 28),
            Text = "正在启动 RideFit AI",
            Margin = new Padding(0, 0, 0, 10),
        };
        var loadingText = new Label
        {
            AutoSize = true,
            ForeColor = Color.FromArgb(78, 95, 89),
            Text = "正在准备姿态识别服务和本地工作台界面。",
            Margin = new Padding(0, 0, 0, 14),
        };
        var loadingProgress = new ProgressBar
        {
            Style = ProgressBarStyle.Marquee,
            MarqueeAnimationSpeed = 35,
            Size = new Size(420, 16),
            Margin = new Padding(0),
        };
        loadingCard.Controls.Add(loadingTitle, 0, 0);
        loadingCard.Controls.Add(loadingText, 0, 1);
        loadingCard.Controls.Add(loadingProgress, 0, 2);
        loadingLayout.Controls.Add(loadingCard, 0, 1);
        _loadingPanel.Controls.Add(loadingLayout);
        _contentHost.Controls.Add(_loadingPanel);

        _logBox.Dock = DockStyle.Fill;
        _logBox.Multiline = true;
        _logBox.ReadOnly = true;
        _logBox.ScrollBars = ScrollBars.Vertical;
        _logBox.BackColor = Color.White;
        _logBox.ForeColor = Color.FromArgb(23, 32, 28);
        _logBox.BorderStyle = BorderStyle.FixedSingle;
        _logBox.Margin = new Padding(12);
        _logBox.Height = 170;
        _logBox.Visible = false;

        root.Controls.Add(topBar, 0, 0);
        root.Controls.Add(_contentHost, 0, 1);
        root.Controls.Add(_logBox, 0, 2);
        Controls.Add(root);
    }

    private static void ConfigureButton(Button button, string text, EventHandler handler)
    {
        button.Text = text;
        button.AutoSize = true;
        button.MinimumSize = new Size(72, 34);
        button.Margin = new Padding(0, 0, 8, 0);
        button.BackColor = Color.FromArgb(23, 107, 85);
        button.ForeColor = Color.White;
        button.FlatStyle = FlatStyle.Flat;
        button.FlatAppearance.BorderSize = 0;
        button.Click += handler;
    }

    private async Task StartRideFitAsync()
    {
        try
        {
            _refreshButton.Enabled = false;
            SetStatus("正在检查项目文件...");
            Log($"项目目录：{_projectRoot}");
            ValidateProject();

            await EnsureBackendAsync();
            await EnsureFrontendAsync();

            await InitializeWebViewAsync();
            SetStatus("RideFit AI 已就绪");
            _refreshButton.Enabled = true;
        }
        catch (Exception ex)
        {
            SetStatus("启动失败");
            Log("启动失败：" + ex.Message);
            MessageBox.Show(this, ex.Message, "RideFit AI 启动失败", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private async Task RestartAsync()
    {
        _refreshButton.Enabled = false;
        if (_webView is not null)
        {
            _webView.Visible = false;
        }
        _loadingPanel.Visible = true;
        StopOwnedProcesses();
        await Task.Delay(800);
        await StartRideFitAsync();
    }

    private async Task InitializeWebViewAsync()
    {
        SetStatus("正在加载桌面界面...");

        try
        {
            RemoveWebViewControl();
            _webView = new WebView2
            {
                Dock = DockStyle.Fill,
                Visible = false,
            };
            _contentHost.Controls.Add(_webView);
            _webView.BringToFront();

            await EnsureWebViewCoreAsync();
        }
        catch (Exception ex)
        {
            ShowWebViewFallback(ex);
            return;
        }

        _webView.CoreWebView2.Settings.AreDevToolsEnabled = true;
        _webView.CoreWebView2.Settings.AreDefaultContextMenusEnabled = true;
        _webView.CoreWebView2.DocumentTitleChanged += (_, _) =>
        {
            if (!string.IsNullOrWhiteSpace(_webView.CoreWebView2.DocumentTitle))
            {
                Text = _webView.CoreWebView2.DocumentTitle;
            }
        };
        _webView.CoreWebView2.NavigationCompleted += (_, eventArgs) =>
        {
            if (eventArgs.IsSuccess)
            {
                _loadingPanel.Visible = false;
                _webView.Visible = true;
                Log("桌面界面已加载。");
            }
            else
            {
                SetStatus("界面加载失败");
                Log($"WebView2 加载失败：{eventArgs.WebErrorStatus}");
                ShowWebViewFallback(new InvalidOperationException($"WebView2 navigation failed: {eventArgs.WebErrorStatus}"));
            }
        };

        _webView.CoreWebView2.Navigate(FrontendUrl);
    }

    private void ShowWebViewFallback(Exception? ex)
    {
        SetStatus(ex is null ? "服务已启动，请打开本地工作台" : "WebView2 加载失败，服务已启动");
        _refreshButton.Enabled = false;
        if (_webView is not null)
        {
            _webView.Visible = false;
        }
        _loadingPanel.Visible = true;
        _loadingPanel.Controls.Clear();

        var layout = new TableLayoutPanel
        {
            Dock = DockStyle.Fill,
            ColumnCount = 1,
            RowCount = 3,
        };
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 50));
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 50));

        var card = new TableLayoutPanel
        {
            AutoSize = true,
            Anchor = AnchorStyles.None,
            BackColor = Color.White,
            Padding = new Padding(30),
            ColumnCount = 1,
            RowCount = 4,
            MaximumSize = new Size(680, 0),
        };
        card.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        card.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        card.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        card.RowStyles.Add(new RowStyle(SizeType.AutoSize));

        var title = new Label
        {
            AutoSize = true,
            Font = new Font(Font.FontFamily, 22F, FontStyle.Bold),
            ForeColor = Color.FromArgb(23, 32, 28),
            Text = ex is null ? "RideFit AI 已启动" : "WebView2 内嵌界面加载失败",
            Margin = new Padding(0, 0, 0, 10),
        };
        var body = new Label
        {
            AutoSize = true,
            MaximumSize = new Size(620, 0),
            ForeColor = Color.FromArgb(78, 95, 89),
            Text = ex is null
                ? "后端和前端服务已经启动。点击下方按钮，或在浏览器打开本地工作台继续演示和测试。"
                : "后端和前端服务已经启动。当前机器的 WebView2 初始化返回错误，"
                    + "可以先在浏览器打开本地工作台继续演示和测试。",
            Margin = new Padding(0, 0, 0, 10),
        };
        var url = new Label
        {
            AutoSize = true,
            Font = new Font(Font.FontFamily, 11F, FontStyle.Bold),
            ForeColor = Color.FromArgb(23, 107, 85),
            Text = FrontendUrl,
            Margin = new Padding(0, 0, 0, 16),
        };
        var actions = new FlowLayoutPanel
        {
            AutoSize = true,
            FlowDirection = FlowDirection.LeftToRight,
            WrapContents = false,
            Margin = new Padding(0),
        };
        var openButton = new Button();
        ConfigureButton(openButton, "打开浏览器", (_, _) => OpenFrontendInBrowser());
        actions.Controls.Add(openButton);

        card.Controls.Add(title, 0, 0);
        card.Controls.Add(body, 0, 1);
        card.Controls.Add(url, 0, 2);
        card.Controls.Add(actions, 0, 3);
        layout.Controls.Add(card, 0, 1);
        _loadingPanel.Controls.Add(layout);

        Log(ex is null ? "浏览器模式 fallback 已显示。" : "WebView2 fallback 已显示。错误：" + ex.Message);
    }

    private void RemoveWebViewControl()
    {
        if (_webView is null)
        {
            return;
        }

        _contentHost.Controls.Remove(_webView);
        _webView.Dispose();
        _webView = null;
    }

    private void OpenFrontendInBrowser()
    {
        try
        {
            Process.Start(new ProcessStartInfo
            {
                FileName = FrontendUrl,
                UseShellExecute = true,
            });
            return;
        }
        catch (Exception ex)
        {
            Log("打开浏览器失败：" + ex.Message);
        }
    }

    private async Task EnsureWebViewCoreAsync()
    {
        var userDataFolder = Path.Combine(
            _projectRoot,
            ".desktop-webview-runs",
            DateTime.Now.ToString("yyyyMMdd-HHmmss") + "-" + Environment.ProcessId);

        try
        {
            Directory.CreateDirectory(userDataFolder);
            Log($"使用 WebView2 用户目录：{userDataFolder}");
            var environment = await CoreWebView2Environment.CreateAsync(userDataFolder: userDataFolder);
            await _webView!.EnsureCoreWebView2Async(environment);
            return;
        }
        catch (Exception ex)
        {
            Log($"WebView2 初始化失败：{ex.Message}");
            throw;
        }
    }

    private async Task EnsureBackendAsync()
    {
        if (await IsPortOpenAsync(BackendPort))
        {
            Log("后端端口 8000 已有服务，复用现有后端。");
            _backendOwned = false;
            await WaitForBackendHealthAsync();
            return;
        }

        var python = Path.Combine(_projectRoot, "backend", ".venv", "Scripts", "python.exe");
        if (!File.Exists(python))
        {
            throw new FileNotFoundException("找不到后端 Python 环境，请先按 README 创建 backend\\.venv。", python);
        }

        SetStatus("正在启动后端...");
        _backendProcess = StartProcess(
            python,
            "-m uvicorn app.main:app --host 127.0.0.1 --port 8000",
            Path.Combine(_projectRoot, "backend"),
            "backend");
        _backendOwned = true;

        await WaitForBackendHealthAsync();
        Log("后端已就绪：http://127.0.0.1:8000");
    }

    private async Task EnsureFrontendAsync()
    {
        if (await IsPortOpenAsync(FrontendPort))
        {
            Log("前端端口 3000 已有服务，复用现有前端。");
            _frontendOwned = false;
            return;
        }

        SetStatus("正在启动前端...");
        var portableNode = _portableRoot is null ? null : Path.Combine(_portableRoot, "runtime", "node", "node.exe");
        var node = File.Exists(portableNode) ? portableNode : FindOnPath("node.exe") ?? FindOnPath("node");
        if (node is null)
        {
            throw new FileNotFoundException("找不到 Node.js。请确认便携包包含 runtime\\node\\node.exe，或本机 node 已加入 PATH。");
        }

        var frontendDir = _portableRoot is null
            ? Path.Combine(_projectRoot, "frontend")
            : Path.Combine(_projectRoot, "frontend");
        var standaloneDir = Path.Combine(frontendDir, ".next", "standalone");
        var standaloneServer = Path.Combine(standaloneDir, "server.js");

        if (_portableRoot is not null)
        {
            standaloneDir = frontendDir;
            standaloneServer = Path.Combine(frontendDir, "server.js");
        }

        if (File.Exists(standaloneServer))
        {
            if (_portableRoot is null)
            {
                CopyDirectoryIfExists(Path.Combine(frontendDir, ".next", "static"), Path.Combine(standaloneDir, ".next", "static"));
                CopyDirectoryIfExists(Path.Combine(frontendDir, "public"), Path.Combine(standaloneDir, "public"));
            }
            _frontendProcess = StartProcess(node, "server.js", standaloneDir, "frontend", new Dictionary<string, string>
            {
                ["PORT"] = "3000",
                ["HOSTNAME"] = "127.0.0.1",
            });
        }
        else
        {
            var npm = FindOnPath("npm.cmd") ?? FindOnPath("npm");
            if (npm is null)
            {
                throw new FileNotFoundException("找不到 npm，且 frontend\\.next\\standalone 不存在。请先运行 npm run build。");
            }
            _frontendProcess = StartProcess(npm, "run dev", frontendDir, "frontend");
        }

        _frontendOwned = true;
        await WaitForPortAsync(FrontendPort, TimeSpan.FromSeconds(45), "前端服务启动超时。");
        Log("前端已就绪：http://127.0.0.1:3000");
    }

    private async Task WaitForBackendHealthAsync()
    {
        using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(2) };
        var deadline = DateTimeOffset.UtcNow.AddSeconds(60);
        Exception? lastError = null;

        while (DateTimeOffset.UtcNow < deadline)
        {
            try
            {
                using var response = await http.GetAsync(BackendHealthUrl);
                if (response.IsSuccessStatusCode)
                {
                    return;
                }
            }
            catch (Exception ex)
            {
                lastError = ex;
            }
            await Task.Delay(800);
        }

        throw new TimeoutException("后端健康检查超时。" + (lastError is null ? "" : " 最后错误：" + lastError.Message));
    }

    private async Task WaitForPortAsync(int port, TimeSpan timeout, string timeoutMessage)
    {
        var deadline = DateTimeOffset.UtcNow.Add(timeout);
        while (DateTimeOffset.UtcNow < deadline)
        {
            if (await IsPortOpenAsync(port))
            {
                return;
            }
            await Task.Delay(600);
        }
        throw new TimeoutException(timeoutMessage);
    }

    private async Task<bool> IsPortOpenAsync(int port)
    {
        try
        {
            using var client = new TcpClient();
            await client.ConnectAsync("127.0.0.1", port).WaitAsync(TimeSpan.FromMilliseconds(700));
            return true;
        }
        catch
        {
            return false;
        }
    }

    private Process StartProcess(
        string fileName,
        string arguments,
        string workingDirectory,
        string logName,
        Dictionary<string, string>? environment = null)
    {
        Log($"启动 {logName}: {fileName} {arguments}");
        var process = new Process
        {
            StartInfo = new ProcessStartInfo
            {
                FileName = fileName,
                Arguments = arguments,
                WorkingDirectory = workingDirectory,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
            },
            EnableRaisingEvents = true,
        };

        if (environment is not null)
        {
            foreach (var pair in environment)
            {
                process.StartInfo.Environment[pair.Key] = pair.Value;
            }
        }

        var processLog = Path.Combine(_logDirectory, $"{logName}.log");
        process.OutputDataReceived += (_, eventArgs) => WriteProcessLine(logName, processLog, eventArgs.Data);
        process.ErrorDataReceived += (_, eventArgs) => WriteProcessLine(logName, processLog, eventArgs.Data);
        process.Exited += (_, _) => Log($"{logName} 已退出，退出码 {process.ExitCode}");

        if (!process.Start())
        {
            throw new InvalidOperationException($"无法启动 {logName}。");
        }

        process.BeginOutputReadLine();
        process.BeginErrorReadLine();
        return process;
    }

    private void StopOwnedProcesses()
    {
        StopProcess(_frontendProcess, _frontendOwned, "前端");
        StopProcess(_backendProcess, _backendOwned, "后端");
        _frontendProcess = null;
        _backendProcess = null;
        _frontendOwned = false;
        _backendOwned = false;
        _refreshButton.Enabled = false;
    }

    private void StopProcess(Process? process, bool owned, string name)
    {
        if (!owned || process is null || process.HasExited)
        {
            return;
        }

        try
        {
            Log($"停止{name}服务...");
            process.Kill(entireProcessTree: true);
            process.WaitForExit(3000);
        }
        catch (Exception ex)
        {
            Log($"停止{name}服务失败：{ex.Message}");
        }
    }

    private void ReloadWorkspace()
    {
        try
        {
            if (_webView?.CoreWebView2 is not null)
            {
                _webView.CoreWebView2.Reload();
            }
        }
        catch (Exception ex)
        {
            Log("刷新界面失败：" + ex.Message);
        }
    }

    private void ToggleLogs()
    {
        _logBox.Visible = !_logBox.Visible;
        _logButton.Text = _logBox.Visible ? "隐藏" : "日志";
    }

    private void ValidateProject()
    {
        var requiredFiles = new[]
        {
            Path.Combine(_projectRoot, "backend", "app", "main.py"),
            _portableRoot is null
                ? Path.Combine(_projectRoot, "frontend", "package.json")
                : Path.Combine(_projectRoot, "frontend", "server.js"),
        };

        foreach (var file in requiredFiles)
        {
            if (!File.Exists(file))
            {
                throw new FileNotFoundException("启动器没有找到 RideFit AI 项目文件。请把 EXE 放在项目目录或 dist 目录中运行。", file);
            }
        }
    }

    private (string ProjectRoot, string? PortableRoot) LocateProjectRoot()
    {
        var start = AppContext.BaseDirectory;
        var current = new DirectoryInfo(start);

        while (current is not null)
        {
            var portableApp = Path.Combine(current.FullName, "app");
            if (File.Exists(Path.Combine(portableApp, "backend", "app", "main.py")) &&
                File.Exists(Path.Combine(portableApp, "frontend", "server.js")))
            {
                return (portableApp, current.FullName);
            }

            if (File.Exists(Path.Combine(current.FullName, "backend", "app", "main.py")) &&
                File.Exists(Path.Combine(current.FullName, "frontend", "package.json")))
            {
                return (current.FullName, null);
            }
            current = current.Parent;
        }

        var fallback = Path.GetFullPath(Path.Combine(start, "..", ".."));
        return (fallback, null);
    }

    private string? FindOnPath(string executable)
    {
        var paths = (Environment.GetEnvironmentVariable("PATH") ?? string.Empty)
            .Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);

        foreach (var path in paths)
        {
            var candidate = Path.Combine(path, executable);
            if (File.Exists(candidate))
            {
                return candidate;
            }
        }

        return null;
    }

    private void CopyDirectoryIfExists(string source, string destination)
    {
        if (!Directory.Exists(source))
        {
            return;
        }

        Directory.CreateDirectory(destination);
        foreach (var file in Directory.EnumerateFiles(source, "*", SearchOption.AllDirectories))
        {
            var relative = Path.GetRelativePath(source, file);
            var target = Path.Combine(destination, relative);
            Directory.CreateDirectory(Path.GetDirectoryName(target)!);
            File.Copy(file, target, overwrite: true);
        }
    }

    private void WriteProcessLine(string name, string processLog, string? line)
    {
        if (string.IsNullOrWhiteSpace(line))
        {
            return;
        }

        var message = $"[{name}] {line}";
        try
        {
            File.AppendAllText(processLog, message + Environment.NewLine);
        }
        catch
        {
            // Logging must never crash the launcher.
        }
        Log(message);
    }

    private void SetStatus(string text)
    {
        if (InvokeRequired)
        {
            BeginInvoke(() => SetStatus(text));
            return;
        }
        _statusLabel.Text = text;
    }

    private void Log(string message)
    {
        var line = $"{DateTime.Now:HH:mm:ss}  {message}";
        try
        {
            File.AppendAllText(_launcherLogPath, line + Environment.NewLine);
        }
        catch
        {
            // Logging must never crash the launcher.
        }

        if (InvokeRequired)
        {
            BeginInvoke(() => AppendLogLine(line));
        }
        else
        {
            AppendLogLine(line);
        }
    }

    private void AppendLogLine(string line)
    {
        _logBox.AppendText(line + Environment.NewLine);
    }
}
