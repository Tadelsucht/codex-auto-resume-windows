"""First-frame or desktop observations for the screen run, and native checks."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "src"), str(ROOT / "tests"), str(ROOT / "scripts" / "build")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import guiscan  # noqa: E402
CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PROBE = r"""
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace CodexAutoResume
{
    internal static class CornerNative
    {
        [DllImport("dwmapi.dll")] internal static extern int DwmGetWindowAttribute(IntPtr h, int attribute, out int value, int size);
        [DllImport("user32.dll")] internal static extern IntPtr SendMessage(IntPtr h, int msg, IntPtr w, IntPtr l);
        [DllImport("user32.dll")] internal static extern bool IsWindowVisible(IntPtr h);
        [DllImport("user32.dll")] internal static extern bool IsWindow(IntPtr h);
        [DllImport("user32.dll")] internal static extern bool ShowWindow(IntPtr h, int command);
        [DllImport("user32.dll")] internal static extern bool GetWindowRect(IntPtr h, out Chrome.RECT r);
        [DllImport("user32.dll")] internal static extern int GetWindowRgn(IntPtr h, IntPtr region);
        [DllImport("user32.dll")] internal static extern int GetWindowLong(IntPtr window, int index);
        [DllImport("user32.dll", EntryPoint = "GetWindowLongPtrW")] internal static extern IntPtr GetWindowLongPtr(IntPtr h, int i);
        [DllImport("gdi32.dll")] internal static extern IntPtr CreateRectRgn(int l, int t, int r, int b);
        [DllImport("gdi32.dll")] internal static extern bool PtInRegion(IntPtr region, int x, int y);
        [DllImport("gdi32.dll")] internal static extern bool DeleteObject(IntPtr o);

        internal const int Away = -30000, SW_SHOWNOACTIVATE = 4, SW_SHOWMINNOACTIVE = 7;

        internal static void Pump(int times)
        {
            for (int i = 0; i < times; i++) { Application.DoEvents(); Thread.Sleep(10); }
        }

        internal static Rectangle Rect(IntPtr h)
        {
            Chrome.RECT r;
            GetWindowRect(h, out r);
            return Rectangle.FromLTRB(r.Left, r.Top, r.Right, r.Bottom);
        }

        internal static List<object> Box(Rectangle r)
        {
            return new List<object> { (double)r.X, (double)r.Y, (double)r.Width, (double)r.Height };
        }

        internal static double Attribute(IntPtr h, int attribute)
        {
            int value;
            return DwmGetWindowAttribute(h, attribute, out value, 4) == 0 ? value : -1;
        }

        internal static bool Cloaked(IntPtr h)
        {
            return Attribute(h, 14) > 0;
        }

        internal static int RegionKind(IntPtr h)
        {
            IntPtr region = CreateRectRgn(0, 0, 0, 0);
            try { return GetWindowRgn(h, region); }
            finally { DeleteObject(region); }
        }

        internal static bool InRegion(IntPtr h, int x, int y)
        {
            IntPtr region = CreateRectRgn(0, 0, 0, 0);
            try { return GetWindowRgn(h, region) == 0 || PtInRegion(region, x, y); }
            finally { DeleteObject(region); }
        }

        // What Windows' question of what the pointer is over gets at `screen`, asked of the deepest child window first.
        internal static int Route(Control parent, Point screen)
        {
            for (int i = 0; i < parent.Controls.Count; i++)
            {
                Control c = parent.Controls[i];
                if (!Soft.OwnVisible(c) || !c.IsHandleCreated) continue;
                Chrome.RECT r;
                GetWindowRect(c.Handle, out r);
                if (screen.X < r.Left || screen.X >= r.Right || screen.Y < r.Top || screen.Y >= r.Bottom) continue;
                int code = Route(c, screen);
                if (code != Chrome.HTTRANSPARENT) return code;
            }
            IntPtr at = (IntPtr)(((screen.Y & 0xFFFF) << 16) | (screen.X & 0xFFFF));
            return SendMessage(parent.Handle, Chrome.WM_NCHITTEST, IntPtr.Zero, at).ToInt32();
        }

        internal static Dictionary<string, object> State(Form window)
        {
            IntPtr h = window.Handle;
            var soft = window as SoftDialog;
            WindowCorner corner = soft == null ? null : soft.OwnCorner;
            ChromeHost chrome = soft == null ? null : soft.CaptionHost;
            Rectangle whole = Rect(h);
            IntPtr companion = corner == null ? IntPtr.Zero : corner.Companion;
            var said = new Dictionary<string, object> {
                { "state", window.WindowState.ToString() },
                { "has", corner != null },
                { "corner", chrome == null ? "none" : chrome.OuterCorner.ToString() },
                { "frameless", chrome != null && chrome.Frameless },
                { "hostCloaks", corner != null && corner.HostCloaks },
                { "preference", Attribute(h, Soft.CornerPreferenceAttribute) },
                { "dwmFrame", Attribute(h, 1) },
                { "region", (double)RegionKind(h) },
                { "window", Box(whole) },
                { "client", new List<object> { (double)window.ClientSize.Width, (double)window.ClientSize.Height } },
                { "companion", companion != IntPtr.Zero && IsWindow(companion) },
                { "companionShown", companion != IntPtr.Zero && IsWindowVisible(companion) },
                { "companionAlpha", (double)(corner == null ? -1 : corner.CompanionAlpha) },
                { "cloaked", Cloaked(h) },
                { "layered", (GetWindowLong(h, -20) & 0x00080000) != 0 } };
            if (soft != null) said["fade"] = (double)soft.FadeAlpha;
            said["outermost"] = new List<object> {
                InRegion(h, 0, whole.Height / 2), InRegion(h, whole.Width - 1, whole.Height / 2),
                InRegion(h, whole.Width / 2, 0), InRegion(h, whole.Width / 2, whole.Height - 1) };
            said["cutCorners"] = new List<object> {
                InRegion(h, 0, 0), InRegion(h, whole.Width - 1, 0), InRegion(h, 0, whole.Height - 1),
                InRegion(h, whole.Width - 1, whole.Height - 1) };
            return said;
        }

        static void Note(List<object> codes, int code)
        {
            if (!codes.Contains((double)code)) codes.Add((double)code);
        }

        // Every edge, every 5 px along it, 0 to 5 px in: the distinct answers, as Windows routes the question.
        internal static Dictionary<string, object> Edges(Form window)
        {
            Rectangle w = Rect(window.Handle);
            var left = new List<object>();
            var right = new List<object>();
            var top = new List<object>();
            var bottom = new List<object>();
            for (int d = 0; d < 5; d++)
            {
                for (int y = w.Top + w.Height / 4; y < w.Bottom - w.Height / 4; y += 5)
                {
                    Note(left, Route(window, new Point(w.Left + d, y)));
                    Note(right, Route(window, new Point(w.Right - 1 - d, y)));
                }
                for (int x = w.Left + w.Width / 4; x < w.Right - w.Width / 4; x += 5)
                {
                    Note(top, Route(window, new Point(x, w.Top + d)));
                    Note(bottom, Route(window, new Point(x, w.Bottom - 1 - d)));
                }
            }
            return new Dictionary<string, object> { { "left", left }, { "right", right }, { "top", top }, { "bottom", bottom } };
        }

        // Shown off the desktop, never activated, and sampled through its opening: whether the companion was ever seen
        // while the dialog was held off the screen, and how far its alpha ever stood from the dialog's own.
        internal static Dictionary<string, object> Open(Form window)
        {
            var said = new Dictionary<string, object>();
            var soft = window as SoftDialog;
            IntPtr h = window.Handle;
            said["made"] = State(window);
            ShowWindow(h, SW_SHOWNOACTIVATE);
            said["first"] = State(window);
            // As it is shown: whether it fades in (OpensWithFade reads false again once it is opaque).
            said["opensWithFade"] = soft != null && soft.OpensWithFade;
            // Whether motion is allowed as it opens - this product's setting, Windows' animations (a CI runner has its
            // client-area animation off), High Contrast: Soft.ReduceMotion, which the dialog's fade itself reads.
            said["motion"] = !Soft.ReduceMotion;
            bool shownWhileCloaked = false, shownBeforeSeen = false;
            double worst = 0, alphas = 0;
            var steps = new List<object>();
            var clock = System.Diagnostics.Stopwatch.StartNew();
            while (clock.ElapsedMilliseconds < 900)
            {
                Application.DoEvents();
                WindowCorner corner = soft == null ? null : soft.OwnCorner;
                if (corner != null && corner.Companion != IntPtr.Zero)
                {
                    bool shown = IsWindowVisible(corner.Companion);
                    if (shown && Cloaked(h)) shownWhileCloaked = true;
                    if (shown && soft.Cloaked) shownBeforeSeen = true;
                    if (shown && !Cloaked(h))
                    {
                        double gap = Math.Abs(corner.CompanionAlpha - soft.FadeAlpha);
                        worst = Math.Max(worst, gap);
                        alphas++;
                        if (steps.Count == 0 || (double)steps[steps.Count - 1] != corner.CompanionAlpha)
                            steps.Add((double)corner.CompanionAlpha);
                    }
                }
                Thread.Sleep(2);
            }
            Pump(5);
            said["shownWhileCloaked"] = shownWhileCloaked;
            said["shownBeforeSeen"] = shownBeforeSeen;
            said["worstGap"] = worst;
            said["samples"] = alphas;
            said["steps"] = steps;
            said["shown"] = State(window);
            return said;
        }
    }

    internal static class DialogCornerProbe
    {
        [STAThread]
        internal static int Main(string[] argv)
        {
            if (argv.Length != 1) return 2;
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
            var said = new Dictionary<string, object>();
            int code = 0;
            try
            {
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Palette.AdoptDesign("soft");
                Palette.Adopt("light");
                // CAR_WINDOWS_ANIMATES=0 stands Windows' animations off in the switch the product reads
                // (Soft.WindowsAnimates), as a CI runner has them; unset, the machine's own answer.
                if (Environment.GetEnvironmentVariable("CAR_WINDOWS_ANIMATES") == "0")
                    Soft.WindowsAnimates = delegate { return false; };
                said["wanted"] = WindowShape.Wanted();
                said["switch"] = WindowShape.Switch;
                said["sizable"] = Scene(true, false);
                said["fixed"] = Scene(false, false);
                Soft.ReduceMotionSetting = true;
                said["still"] = Scene(false, false);
                Soft.ReduceMotionSetting = false;
                foreach (string design in new[] { "classic", "plain" })
                {
                    Palette.AdoptDesign(design);
                    said[design] = Scene(false, false);
                }
                Palette.AdoptDesign("soft");

            }
            catch (Exception e) { said["error"] = e.ToString(); code = 3; }
            File.WriteAllText(argv[0], Json.Write(said), new UTF8Encoding(false));
            return code;
        }

        static Form Owner()
        {
            var owner = new Form();
            owner.FormBorderStyle = FormBorderStyle.None;
            owner.ShowInTaskbar = false;
            owner.StartPosition = FormStartPosition.Manual;
            owner.Location = new Point(CornerNative.Away, CornerNative.Away);
            owner.Size = new Size(900, 700);
            IntPtr h = owner.Handle;
            CornerNative.ShowWindow(h, CornerNative.SW_SHOWNOACTIVATE);
            CornerNative.Pump(3);
            return owner;
        }

        static SoftDialog Plain(bool sizable)
        {
            var d = new SoftDialog();
            d.Text = "A dialog of the Dashboard's";
            d.BackColor = Palette.Canvas;
            Soft.DialogBar(d);
            d.FormBorderStyle = sizable ? FormBorderStyle.Sizable : FormBorderStyle.FixedDialog;
            d.MinimizeBox = sizable;
            d.MaximizeBox = sizable;
            d.StartPosition = FormStartPosition.Manual;
            d.Location = new Point(CornerNative.Away + 100, CornerNative.Away + 100);
            d.ShowInTaskbar = false;
            d.ClientSize = new Size(Soft.Px(360), Soft.Px(220));
            return d;
        }

        static Dictionary<string, object> Scene(bool sizable, bool contrast)
        {
            Form owner = Owner();
            SoftDialog dialog = Plain(sizable);
            dialog.Owner = owner;
            Dictionary<string, object> said = CornerNative.Open(dialog);
            Padding frame = Chrome.Frame((int)CornerNative.GetWindowLongPtr(dialog.Handle, -16).ToInt64(),
                                         (int)CornerNative.GetWindowLongPtr(dialog.Handle, -20).ToInt64());
            said["styleFrame"] = new List<object> { (double)frame.Left, (double)frame.Top, (double)frame.Right, (double)frame.Bottom };
            said["edges"] = CornerNative.Edges(dialog);
            said["sizableLayout"] = dialog.CaptionHost.Layout().Sizable;
            if (sizable && !contrast)
            {
                CornerNative.ShowWindow(dialog.Handle, CornerNative.SW_SHOWMINNOACTIVE);
                CornerNative.Pump(5);
                said["minimised"] = CornerNative.State(dialog);
                CornerNative.ShowWindow(dialog.Handle, CornerNative.SW_SHOWNOACTIVATE);
                CornerNative.Pump(5);
                said["back"] = CornerNative.State(dialog);
            }
            WindowCorner corner = dialog.OwnCorner;
            IntPtr companion = corner == null ? IntPtr.Zero : corner.Companion;
            dialog.Close();
            dialog.Dispose();
            CornerNative.Pump(3);
            said["companionGone"] = companion == IntPtr.Zero || !CornerNative.IsWindow(companion);
            owner.Close();
            owner.Dispose();
            return said;
        }
    }
}
"""


class _Probe:
    answer: dict = {}
    failure: str | None = None
    folder = None

    @classmethod
    def run(cls):
        if cls.answer or cls.failure:
            return
        cls.folder = tempfile.TemporaryDirectory(prefix="car-dialog-corner-")
        work = Path(cls.folder.name)
        probe = work / "DialogCornerProbe.cs"
        probe.write_text(PROBE, encoding="utf-8")
        exe = work / "DialogCorner.exe"
        built = subprocess.run([str(CSC), "/nologo", "/target:winexe", "/platform:x64", "/optimize+", "/out:" + str(exe),
                                "/main:CodexAutoResume.DialogCornerProbe", "/win32manifest:" + str(ROOT / "src" / "gui" / "app.manifest"),
                                "/reference:System.dll", "/reference:System.Drawing.dll", "/reference:System.Windows.Forms.dll",
                                *[str(path) for path in guiscan.sources()], str(probe)],
                               capture_output=True, timeout=600, creationflags=NO_WINDOW)
        if built.returncode != 0:
            cls.failure = "the probe did not compile: " + built.stdout.decode("mbcs", "replace")[-3000:]
            return
        out = work / "out.json"
        environment = dict(os.environ, CODEX_HOME=str(work / "no-codex"), LOCALAPPDATA=str(work / "no-local"))
        # Shown as a person's dialog is - cloaked, then faded in - never as a still takes one.
        environment.pop("CODEX_AR_STILL_READY", None)
        done = subprocess.run([str(exe), str(out)], capture_output=True, timeout=600,
                              creationflags=NO_WINDOW, env=environment)
        cls.answer = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
        if done.returncode != 0 or "error" in cls.answer or not cls.answer:
            cls.failure = "the probe failed (exit %d): %s" % (done.returncode, cls.answer.get("error"))


@unittest.skipUnless(os.name == "nt" and CSC.is_file(), "needs Windows and the in-box C# compiler")
class ScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _Probe.run()
        if _Probe.folder is not None:
            cls.addClassCleanup(_Probe.folder.cleanup)
        cls.answer = _Probe.answer

    def setUp(self):
        if _Probe.failure:
            self.fail(_Probe.failure)

    def wanted(self):
        if not self.answer["wanted"]:
            self.skipTest("this machine gives a window no corner of its own (WindowShape.Wanted)")

    def test_the_companion_is_held_off_with_the_dialog_and_fades_in_with_it(self):
        """Held off while the dialog is; then, only where motion is allowed (Soft.ReduceMotion: this product's setting,
        Windows' animations - off on a CI runner - and High Contrast), the dialog fades in and its companion with it;
        where it is not, both are opaque as soon as the dialog is seen."""
        self.wanted()
        for name in ("sizable", "fixed", "classic", "plain"):
            said = self.answer[name]
            with self.subTest(name=name, motion=said["motion"]):
                self.assertEqual(said["opensWithFade"], said["motion"], "the dialog fades only where motion is allowed")
                self.assertTrue(said["first"]["cloaked"], "held off the screen as it is shown, as before")
                self.assertFalse(said["first"]["companionShown"], "no edge or shadow round a dialog not yet seen")
                self.assertFalse(said["shownWhileCloaked"])
                self.assertFalse(said["shownBeforeSeen"])
                self.assertGreater(said["samples"], 0, "the companion was seen with the dialog")
                self.assertEqual(said["worstGap"], 0, "at the dialog's own alpha at every step")
                steps = said["steps"]
                if not said["motion"]:
                    self.assertEqual(steps, [255], "no fade with motion off: opaque at once")
                    continue
                self.assertLess(steps[0], 128, "it fades in from near clear with the dialog: %r" % (steps,))
                self.assertEqual(steps[-1], 255)
                self.assertEqual(steps, sorted(steps), "never darker and lighter again")

    def test_with_motion_reduced_the_companion_is_opaque_as_soon_as_the_dialog_is_seen(self):
        self.wanted()
        said = self.answer["still"]
        self.assertFalse(said["opensWithFade"])
        self.assertFalse(said["first"]["companionShown"])
        self.assertFalse(said["shownWhileCloaked"])
        self.assertEqual(said["steps"], [255])


class SourceTests(unittest.TestCase):
    def test_the_edge_shows_and_fades_with_its_owner(self):
        source = (ROOT / "src/rust/crates/car-platform/src/ui/window.rs").read_text(encoding="utf-8")
        self.assertIn('self.inner.edge().map_or(Ok(()), |edge| edge.show(content))', source)
        self.assertIn('self.inner.edge().map_or(Ok(()), |edge| edge.fade(alpha))', source)

    def test_only_resizable_dialogs_grip_the_edges(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('sizable: matches!(self.sizing, Sizing::Resizable { .. }),', source)
        source = (ROOT / "src/rust/crates/car-platform/src/ui/frame.rs").read_text(encoding="utf-8")
        self.assertIn('Grip::Fixed | Grip::Maximised => return None,', source)
