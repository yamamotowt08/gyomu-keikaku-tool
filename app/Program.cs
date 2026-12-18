using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace GyomuKeikaku
{
    static class Program
    {
        internal const string Title = "業務計画書づくり";
        // 作業用のフォルダは各自のパソコンに作る（共有フォルダに書き込まないように）
        internal static readonly string LocalDir =
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "GyomuKeikaku");
        internal static string LibDir;

        [STAThread]
        static void Main()
        {
            try { LibDir = ExtractLibraries(); }
            catch (Exception ex)
            {
                MessageBox.Show("起動の準備ができませんでした。\n\n" + ex.Message, Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }
            // EXE の横に WebView2 の DLL がないときは、取り出した DLL を使う
            AppDomain.CurrentDomain.AssemblyResolve += (s, e) =>
            {
                string path = Path.Combine(LibDir, new AssemblyName(e.Name).Name + ".dll");
                return File.Exists(path) ? Assembly.LoadFrom(path) : null;
            };
            Run();
        }

        // WebView2 の型を使うのは、DLL の読み込み先を決めたあと（このメソッドの中）から
        [MethodImpl(MethodImplOptions.NoInlining)]
        static void Run()
        {
            CoreWebView2Environment.SetLoaderDllFolderPath(LibDir);
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
        }

        // EXE の中に入れてある WebView2 の DLL を、作業用のフォルダに取り出す（版ごとのフォルダ）
        static string ExtractLibraries()
        {
            string dir = Path.Combine(LocalDir, "lib", Assembly.GetExecutingAssembly().GetName().Version + "-x86");
            Directory.CreateDirectory(dir);
            ExtractResource("lib.Microsoft.Web.WebView2.Core.dll", Path.Combine(dir, "Microsoft.Web.WebView2.Core.dll"));
            ExtractResource("lib.Microsoft.Web.WebView2.WinForms.dll", Path.Combine(dir, "Microsoft.Web.WebView2.WinForms.dll"));
            ExtractResource("native.x86.WebView2Loader.dll", Path.Combine(dir, "WebView2Loader.dll"));
            return dir;
        }

        internal static void ExtractResource(string name, string path)
        {
            using (Stream src = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
            {
                if (src == null) throw new FileNotFoundException("アプリの中に " + name + " が見つかりません。");
                if (File.Exists(path) && new FileInfo(path).Length == src.Length) return; // 取り出し済み
                string tmp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
                using (Stream dst = File.Create(tmp)) src.CopyTo(dst);
                try
                {
                    if (File.Exists(path)) File.Delete(path);
                    File.Move(tmp, path);
                }
                catch (IOException) when (File.Exists(path))
                {
                    File.Delete(tmp); // ほかに起動中のアプリが使っているときは、そのファイルをそのまま使う
                }
            }
        }
    }

    // 業務計画書づくり（HTML）を、Edge の部品（WebView2）で表示するアプリ。
    // ブラウザ版との違いは、入れた Word（.doc・.rtf）と DocuWorks を、パソコンの Word・DocuWorks で開いて読むこと。
    sealed class MainForm : Form
    {
        const string Host = "gyomu-keikaku.local"; // アプリの中だけで使うアドレス
        const string ToolName = "業務計画書づくり.html";
        const string RuntimeUrl = "https://developer.microsoft.com/microsoft-edge/webview2/";

        readonly WebView2 web = new WebView2 { Dock = DockStyle.Fill };
        string convDir;

        public MainForm()
        {
            Text = Program.Title;
            Size = new Size(1200, 900);
            StartPosition = FormStartPosition.CenterScreen;
            WindowState = FormWindowState.Maximized;
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { /* アイコンがなくても動く */ }
            Controls.Add(web);
            Load += async (s, e) => await StartAsync();
        }

        async Task StartAsync()
        {
            try
            {
                string appDir = Path.Combine(Program.LocalDir, "app");
                Directory.CreateDirectory(appDir);
                // ツール本体は EXE の中に入っている。毎回取り出し直して、EXE と同じ版を使う
                string target = Path.Combine(appDir, ToolName);
                if (File.Exists(target)) File.Delete(target);
                Program.ExtractResource("tool.html", target);
                // Word・DocuWorks で作ったファイルの置き場所（前回の分は消す）
                convDir = Path.Combine(appDir, "conv");
                try { if (Directory.Exists(convDir)) Directory.Delete(convDir, true); } catch { /* 消せなくても続ける */ }
                Directory.CreateDirectory(convDir);

                var env = await CoreWebView2Environment.CreateAsync(null, Path.Combine(Program.LocalDir, "WebView2"));
                await web.EnsureCoreWebView2Async(env);
                CoreWebView2 core = web.CoreWebView2;
                core.SetVirtualHostNameToFolderMapping(Host, appDir, CoreWebView2HostResourceAccessKind.Allow);

                core.NewWindowRequested += (s, e) => { e.Handled = true; OpenInBrowser(e.Uri); };
                core.NavigationStarting += (s, e) =>
                {
                    if (!IsTool(e.Uri)) { e.Cancel = true; OpenInBrowser(e.Uri); }
                };
                core.DocumentTitleChanged += (s, e) => Text = string.IsNullOrEmpty(core.DocumentTitle) ? Program.Title : core.DocumentTitle;
                core.WebMessageReceived += (s, e) => OnWebMessage(core, e);

                core.Navigate("https://" + Host + "/" + Uri.EscapeDataString(ToolName));
            }
            catch (WebView2RuntimeNotFoundException)
            {
                if (MessageBox.Show(this,
                        "このパソコンには、アプリが使う「Microsoft Edge WebView2 ランタイム」が入っていません。\n\n" +
                        "ダウンロードのページを開きますか？（入れるには、パソコン管理担当の許可が必要なことがあります）",
                        Program.Title, MessageBoxButtons.YesNo, MessageBoxIcon.Warning) == DialogResult.Yes)
                    OpenInBrowser(RuntimeUrl);
                Close();
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, "起動できませんでした。\n\n" + ex.Message, Program.Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
                Close();
            }
        }

        // ツールからの頼みごと：入れたファイルを Word・DocuWorks で開いて読む。
        // ファイルは postMessageWithAdditionalObjects で届くので、パソコンの上の場所（Path）がわかる。
        //   WordPdf       … Word で PDF にする（特記仕様書の .doc・.rtf）
        //   WordDocx      … Word で .docx にする（ひな形の .doc）
        //   DocuWorksText … ページごとの文字を返す（特記仕様書の DocuWorks）
        //   DocuWorksPdf  … 1 ページ目を PDF にする（位置図の DocuWorks）
        void OnWebMessage(CoreWebView2 core, CoreWebView2WebMessageReceivedEventArgs e)
        {
            if (!IsTool(e.Source)) return;
            string msg;
            try { msg = e.TryGetWebMessageAsString(); } catch (ArgumentException) { return; }
            if (!Regex.IsMatch(msg ?? "", "\"type\"\\s*:\\s*\"read\"")) return;
            var mi = Regex.Match(msg, "\"id\"\\s*:\\s*\"([A-Za-z0-9]+)\"");
            var mk = Regex.Match(msg, "\"kind\"\\s*:\\s*\"([A-Za-z]+)\"");
            if (!mi.Success) return;
            string id = mi.Groups[1].Value, kind = mk.Success ? mk.Groups[1].Value : "";
            string src = null;
            var objs = e.AdditionalObjects;
            if (objs != null && objs.Count > 0 && objs[0] is CoreWebView2File f) src = f.Path;
            if (string.IsNullOrEmpty(src) || !File.Exists(src))
            {
                Reply(core, id, "\"error\":" + Json("ファイルの場所がわかりませんでした"));
                return;
            }
            RunSta(() =>
            {
                switch (kind)
                {
                    case "DocuWorksText":
                        {
                            var pages = Reader.DocuWorksText(src, Path.Combine(convDir, id + ".txt"));
                            var sb = new StringBuilder("\"pages\":[");
                            for (int i = 0; i < pages.Count; i++) sb.Append(i > 0 ? "," : "").Append(Json(pages[i]));
                            return sb.Append(']').ToString();
                        }
                    case "DocuWorksPdf":
                        Reader.DocuWorksFirstPageToPdf(src, Path.Combine(convDir, id + ".pdf"));
                        return Url(id + ".pdf");
                    case "WordDocx":
                        Reader.WordSave(src, Path.Combine(convDir, id + ".docx"), 16); // 16 = .docx
                        return Url(id + ".docx");
                    default:
                        Reader.WordSave(src, Path.Combine(convDir, id + ".pdf"), 17);  // 17 = PDF
                        return Url(id + ".pdf");
                }
            }).ContinueWith(t =>
            {
                string body = t.Exception != null ? "\"error\":" + Json(t.Exception.GetBaseException().Message) : t.Result;
                BeginInvoke((Action)(() => Reply(core, id, body)));
            });
        }

        static string Url(string name) => "\"url\":" + Json("https://" + Host + "/conv/" + name);

        static void Reply(CoreWebView2 core, string id, string body)
        {
            try { core.PostWebMessageAsJson("{\"type\":\"readDone\",\"id\":\"" + id + "\"," + body + "}"); }
            catch { /* 画面を閉じたあとなど */ }
        }

        // Word は STA のスレッドから動かす（画面が固まらないように、別のスレッドで）
        static Task<string> RunSta(Func<string> action)
        {
            var tcs = new TaskCompletionSource<string>();
            var th = new Thread(() =>
            {
                try { tcs.SetResult(action()); }
                catch (Exception ex) { tcs.SetException(ex); }
            });
            th.SetApartmentState(ApartmentState.STA);
            th.IsBackground = true;
            th.Start();
            return tcs.Task;
        }

        static string Json(string s)
        {
            var sb = new StringBuilder("\"");
            foreach (char c in s)
            {
                if (c == '"' || c == '\\') sb.Append('\\').Append(c);
                else if (c < ' ') sb.AppendFormat("\\u{0:x4}", (int)c);
                else sb.Append(c);
            }
            return sb.Append('"').ToString();
        }

        static bool IsTool(string uri) =>
            uri != null && uri.StartsWith("https://" + Host + "/", StringComparison.OrdinalIgnoreCase);

        static void OpenInBrowser(string uri)
        {
            if (uri == null || !(uri.StartsWith("https://") || uri.StartsWith("http://"))) return;
            try { Process.Start(new ProcessStartInfo(uri) { UseShellExecute = true }); } catch { /* 開けなくても続ける */ }
        }
    }

    // Word・DocuWorks を読む
    static class Reader
    {
        static readonly object Lock = new object(); // 1 つずつ順に

        /* ---------- Word：Word を裏で動かして、PDF（17）か .docx（16）で保存する ---------- */
        public static void WordSave(string src, string dst, int format)
        {
            lock (Lock)
            {
                Type t = Type.GetTypeFromProgID("Word.Application");
                if (t == null) throw new Exception("このパソコンに Word が入っていないようです");
                dynamic word = null, doc = null;
                try
                {
                    word = Activator.CreateInstance(t);
                    word.DisplayAlerts = 0; // 確認の画面を出さない
                    doc = word.Documents.Open(FileName: src, ConfirmConversions: false, ReadOnly: true,
                        AddToRecentFiles: false, Visible: false, NoEncodingDialog: true);
                    if (format == 17)
                        // OptimizeFor 0 = 印刷用、Item 0 = 本文（コメントなどは入れない）
                        doc.ExportAsFixedFormat(OutputFileName: dst, ExportFormat: 17, OpenAfterExport: false,
                            OptimizeFor: 0, Item: 0, IncludeDocProps: false, CreateBookmarks: 0, BitmapMissingFonts: true);
                    else
                        doc.SaveAs2(FileName: dst, FileFormat: format, AddToRecentFiles: false);
                }
                catch (COMException ex)
                {
                    throw new Exception("Word で開けませんでした：" + ex.Message);
                }
                finally
                {
                    if (doc != null)
                    {
                        try { doc.Close(SaveChanges: 0); } catch { /* 閉じられなくても続ける */ }
                        Marshal.FinalReleaseComObject((object)doc);
                    }
                    if (word != null)
                    {
                        // 使う人が開いている Word と同じものだったときは、終わらせない
                        try { if ((int)word.Documents.Count == 0) word.Quit(SaveChanges: 0); } catch { /* 続ける */ }
                        Marshal.FinalReleaseComObject((object)word);
                    }
                }
            }
            if (!File.Exists(dst)) throw new Exception("Word で保存し直せませんでした");
        }

        /* ---------- DocuWorks：DocuWorks の部品（xdwapi.dll）で読む ---------- */
        const int XDW_OPEN_READONLY = 0, XDW_AUTH_NODIALOGUE = 1;
        const int XDW_IMAGE_COLOR = 1, XDW_IMAGE_PDF = 3;
        const int XDW_COMPRESS_HIGHQUALITY = 2, XDW_COMPRESS_MRC_HIGHQUALITY = 9, XDW_CONVERT_MRC_OS = 1;
        const int Dpi = 300;

        [StructLayout(LayoutKind.Sequential)]
        struct XDW_OPEN_MODE_EX { public int nSize, nOption, nAuthMode; }

        [StructLayout(LayoutKind.Sequential)]
        struct XDW_DOCUMENT_INFO
        {
            public int nSize, nPages, nVersion, nOriginalData, nDocType, nPermission,
                nShowAnnotations, nDocuments, nBinderColor, nBinderSize;
        }

        [StructLayout(LayoutKind.Sequential)]
        struct XDW_IMAGE_OPTION_EX { public int nSize, nDpi, nColor, nImageType; public IntPtr pDetailOption; }

        [StructLayout(LayoutKind.Sequential)]
        struct XDW_IMAGE_OPTION_PDF { public int nSize, nCompress, nConvertMethod, nEndOfMultiPages; }

        [DllImport("xdwapi.dll", CharSet = CharSet.Unicode)]
        static extern int XDW_OpenDocumentHandleW(string path, out IntPtr handle, ref XDW_OPEN_MODE_EX mode);
        [DllImport("xdwapi.dll", CharSet = CharSet.Ansi)]
        static extern int XDW_OpenDocumentHandle(string path, out IntPtr handle, ref XDW_OPEN_MODE_EX mode);
        [DllImport("xdwapi.dll")]
        static extern int XDW_CloseDocumentHandle(IntPtr handle, IntPtr reserved);
        [DllImport("xdwapi.dll")]
        static extern int XDW_GetDocumentInformation(IntPtr handle, ref XDW_DOCUMENT_INFO info);
        // ページの文字（DocuWorks で作ったときの文字・OCR の文字）をテキストファイルに書き出す
        [DllImport("xdwapi.dll", CharSet = CharSet.Ansi)]
        static extern int XDW_GetPageTextToFile(IntPtr handle, int page, string outputPath, IntPtr reserved);
        [DllImport("xdwapi.dll", CharSet = CharSet.Unicode)]
        static extern int XDW_ConvertPageToImageFileW(IntPtr handle, int page, string path, ref XDW_IMAGE_OPTION_EX option);
        [DllImport("xdwapi.dll", CharSet = CharSet.Ansi)]
        static extern int XDW_ConvertPageToImageFile(IntPtr handle, int page, string path, ref XDW_IMAGE_OPTION_EX option);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
        static extern bool SetDllDirectory(string path);

        static bool dllReady;

        // xdwapi.dll がいつもの場所で見つからないときは、DocuWorks を入れたフォルダから探す
        static void PrepareDll()
        {
            if (dllReady) return;
            dllReady = true;
            foreach (string root in new[] {
                Environment.GetFolderPath(Environment.SpecialFolder.SystemX86),
                Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
                Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles) })
            {
                if (string.IsNullOrEmpty(root)) continue;
                if (File.Exists(Path.Combine(root, "xdwapi.dll"))) return;
                foreach (string maker in new[] { "FUJIFILM", "Fuji Xerox" })
                    foreach (string sub in new[] { @"DocuWorks\bin", "DocuWorks" })
                    {
                        string dir = Path.Combine(root, maker, sub);
                        if (File.Exists(Path.Combine(dir, "xdwapi.dll"))) { SetDllDirectory(dir); return; }
                    }
            }
        }

        // 文書を開いて、終わったら閉じる（wide = Unicode 版の関数が使えるか）
        static T WithDocument<T>(string src, Func<IntPtr, int, bool, T> action)
        {
            lock (Lock)
            {
                PrepareDll();
                IntPtr h = IntPtr.Zero;
                try
                {
                    var mode = new XDW_OPEN_MODE_EX { nOption = XDW_OPEN_READONLY, nAuthMode = XDW_AUTH_NODIALOGUE };
                    mode.nSize = Marshal.SizeOf(mode);
                    bool wide = true;
                    int r;
                    try { r = XDW_OpenDocumentHandleW(src, out h, ref mode); }
                    catch (EntryPointNotFoundException) { wide = false; r = XDW_OpenDocumentHandle(src, out h, ref mode); } // DocuWorks 7 まで
                    Check(r, "開けませんでした");

                    var info = new XDW_DOCUMENT_INFO();
                    info.nSize = Marshal.SizeOf(info);
                    Check(XDW_GetDocumentInformation(h, ref info), "ページ数がわかりませんでした");
                    if (info.nPages < 1) throw new Exception("DocuWorks の文書にページがありません");
                    return action(h, info.nPages, wide);
                }
                catch (DllNotFoundException)
                {
                    throw new Exception("このパソコンに DocuWorks が入っていないか、DocuWorks の部品（xdwapi.dll）が見つかりませんでした");
                }
                catch (BadImageFormatException)
                {
                    throw new Exception("DocuWorks の部品（xdwapi.dll）を読み込めませんでした（32 ビット／64 ビットの違い）");
                }
                finally
                {
                    if (h != IntPtr.Zero) XDW_CloseDocumentHandle(h, IntPtr.Zero);
                }
            }
        }

        public static List<string> DocuWorksText(string src, string tmp)
        {
            return WithDocument(src, (h, pages, wide) =>
            {
                var list = new List<string>();
                int failed = 0, last = 0;
                for (int p = 1; p <= pages; p++)
                {
                    if (File.Exists(tmp)) File.Delete(tmp);
                    int r = XDW_GetPageTextToFile(h, p, tmp, IntPtr.Zero);
                    if (r < 0 || !File.Exists(tmp)) { failed++; last = r; list.Add(""); continue; }
                    list.Add(ReadText(tmp));
                }
                if (File.Exists(tmp)) File.Delete(tmp);
                if (failed == pages && last < 0) Check(last, "読めませんでした");
                return list;
            });
        }

        // 1 ページ目を、画像の PDF にする（位置図をツールの中で絵にするため）
        public static void DocuWorksFirstPageToPdf(string src, string pdf)
        {
            WithDocument(src, (h, pages, wide) =>
            {
                int r = Export(h, pdf, XDW_COMPRESS_MRC_HIGHQUALITY, wide);
                if (r < 0) { TryDelete(pdf); r = Export(h, pdf, XDW_COMPRESS_HIGHQUALITY, wide); }
                Check(r, "PDF に書き出せませんでした");
                return 0;
            });
            if (!File.Exists(pdf)) throw new Exception("DocuWorks の文書を PDF にできませんでした");
        }

        static int Export(IntPtr h, string pdf, int compress, bool wide)
        {
            var popt = new XDW_IMAGE_OPTION_PDF { nCompress = compress, nConvertMethod = XDW_CONVERT_MRC_OS, nEndOfMultiPages = 1 };
            popt.nSize = Marshal.SizeOf(popt);
            IntPtr p = Marshal.AllocHGlobal(popt.nSize);
            try
            {
                Marshal.StructureToPtr(popt, p, false);
                var opt = new XDW_IMAGE_OPTION_EX { nDpi = Dpi, nColor = XDW_IMAGE_COLOR, nImageType = XDW_IMAGE_PDF, pDetailOption = p };
                opt.nSize = Marshal.SizeOf(opt);
                return wide ? XDW_ConvertPageToImageFileW(h, 1, pdf, ref opt) : XDW_ConvertPageToImageFile(h, 1, pdf, ref opt);
            }
            finally { Marshal.FreeHGlobal(p); }
        }

        // 書き出された文字は Shift_JIS のことが多い（UTF-16・UTF-8 にも対応）
        static string ReadText(string path)
        {
            byte[] b = File.ReadAllBytes(path);
            if (b.Length >= 2 && b[0] == 0xFF && b[1] == 0xFE) return Encoding.Unicode.GetString(b, 2, b.Length - 2);
            if (b.Length >= 3 && b[0] == 0xEF && b[1] == 0xBB && b[2] == 0xBF) return Encoding.UTF8.GetString(b, 3, b.Length - 3);
            try { return new UTF8Encoding(false, true).GetString(b); }
            catch (DecoderFallbackException) { return Encoding.GetEncoding(932).GetString(b); }
        }

        static void Check(int r, string what)
        {
            if (r >= 0) return;
            string why;
            switch ((uint)r)
            {
                case 0x80040001: why = "DocuWorks が入っていません"; break;
                case 0x80070002: why = "ファイルが見つかりません"; break;
                case 0x80070005: why = "ファイルを読む権限がありません"; break;
                case 0x80070020: why = "ほかのアプリがファイルを使っています。DocuWorks で開いていたら閉じてください"; break;
                case 0x8007000B: why = "DocuWorks の文書として読めません"; break;
                case 0x800E0004: why = "新しい版の DocuWorks で作られた文書です"; break;
                case 0x80040003: why = "パスワードや署名で守られた文書です"; break;
                default: why = "エラー 0x" + ((uint)r).ToString("X8"); break;
            }
            throw new Exception("DocuWorks の文書を" + what + "（" + why + "）");
        }

        static void TryDelete(string path)
        {
            try { if (File.Exists(path)) File.Delete(path); } catch { /* 続ける */ }
        }
    }
}
