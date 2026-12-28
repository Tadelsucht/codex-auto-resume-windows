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
for _path in (str(ROOT / "src"), str(ROOT / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import guiscan  # noqa: E402
CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

PROBE = r"""
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace CodexAutoResume
{
    internal static class CardNative
    {
        [DllImport("user32.dll")] internal static extern bool ShowWindow(IntPtr window, int command);
        [DllImport("user32.dll")] internal static extern bool IsWindow(IntPtr window);
        [DllImport("user32.dll")] internal static extern bool IsWindowVisible(IntPtr window);
        [DllImport("user32.dll")] internal static extern IntPtr GetWindow(IntPtr window, int command);
        [DllImport("user32.dll")] internal static extern int GetWindowLong(IntPtr window, int index);
        [DllImport("user32.dll")] internal static extern bool GetWindowRect(IntPtr window, out Chrome.RECT rect);
        [DllImport("user32.dll")] internal static extern int GetWindowRgn(IntPtr window, IntPtr region);
        [DllImport("user32.dll")] internal static extern IntPtr SendMessage(IntPtr window, int message, IntPtr w, IntPtr l);
        [DllImport("user32.dll")] internal static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] internal static extern bool GetLayeredWindowAttributes(IntPtr window, out int key, out byte alpha, out int flags);
        [DllImport("gdi32.dll")] internal static extern IntPtr CreateRectRgn(int l, int t, int r, int b);
        [DllImport("dwmapi.dll")] internal static extern int DwmGetWindowAttribute(IntPtr window, int attribute, out Chrome.RECT value, int size);
        [DllImport("dwmapi.dll", EntryPoint = "DwmGetWindowAttribute")] internal static extern int DwmCloaked(IntPtr window, int attribute, out int value, int size);

        // DWMWA_CLOAKED: nonzero while DWM holds the window off the screen.
        internal static bool Cloaked(IntPtr h)
        {
            int value;
            return DwmCloaked(h, 14, out value, 4) == 0 && value != 0;
        }
        [DllImport("gdi32.dll")] internal static extern bool DeleteObject(IntPtr o);
        internal const int Away = -30000, SW_SHOWNOACTIVATE = 4, GW_OWNER = 4, GW_HWNDNEXT = 2, GWL_EXSTYLE = -20;

        internal static void Pump(int times)
        {
            for (int i = 0; i < times; i++) { Application.DoEvents(); Thread.Sleep(10); }
        }

        internal static List<object> Box(Rectangle r)
        {
            return new List<object> { (double)r.X, (double)r.Y, (double)r.Width, (double)r.Height };
        }

        internal static Rectangle WindowRect(IntPtr h)
        {
            Chrome.RECT r;
            GetWindowRect(h, out r);
            return Rectangle.FromLTRB(r.Left, r.Top, r.Right, r.Bottom);
        }

        // What shows of a window: its own rectangle where it has a region, Windows' visible frame otherwise.
        internal static Rectangle Shown(IntPtr h)
        {
            if (HasRegion(h)) return WindowRect(h);
            Chrome.RECT r;
            if (DwmGetWindowAttribute(h, 9, out r, Marshal.SizeOf(typeof(Chrome.RECT))) == 0)
                return Rectangle.FromLTRB(r.Left, r.Top, r.Right, r.Bottom);
            return WindowRect(h);
        }

        internal static bool HasRegion(IntPtr h)
        {
            IntPtr region = CreateRectRgn(0, 0, 0, 0);
            int kind = GetWindowRgn(h, region);
            DeleteObject(region);
            return kind > 1;
        }

        // Whether `below` comes after `above` in the z-order before `stop` does.
        internal static bool Under(IntPtr above, IntPtr below, IntPtr stop)
        {
            for (IntPtr at = GetWindow(above, GW_HWNDNEXT); at != IntPtr.Zero; at = GetWindow(at, GW_HWNDNEXT))
            {
                if (at == below) return true;
                if (at == stop) return false;
            }
            return false;
        }
    }

    internal static class DialogCardProbe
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
                said["veil"] = Veils();
            }
            catch (Exception e) { said["error"] = e.ToString(); code = 3; }
            File.WriteAllText(argv[0], Json.Write(said), new UTF8Encoding(false));
            return code;
        }

        static SoftDialog Plain(string text)
        {
            var d = new SoftDialog();
            d.Text = text;
            d.BackColor = Palette.Canvas;
            Soft.DialogBar(d);
            d.StartPosition = FormStartPosition.Manual;
            d.Location = new Point(CardNative.Away, CardNative.Away);
            d.ShowInTaskbar = false;
            d.ClientSize = new Size(320, 160);
            return d;
        }

        static Form Owner(bool region)
        {
            var owner = new Form();
            owner.FormBorderStyle = FormBorderStyle.None;
            owner.ShowInTaskbar = false;
            owner.StartPosition = FormStartPosition.Manual;
            owner.Location = new Point(CardNative.Away, CardNative.Away);
            owner.Size = new Size(640, 480);
            if (region)
            {
                var path = new GraphicsPath();
                path.AddEllipse(0, 0, 640, 480);
                owner.Region = new Region(path);
            }
            IntPtr h = owner.Handle;
            CardNative.ShowWindow(h, CardNative.SW_SHOWNOACTIVATE);
            CardNative.Pump(3);
            return owner;
        }

        static Dictionary<string, object> Veiled(SoftDialog dialog, Form owner)
        {
            var said = new Dictionary<string, object>();
            DialogVeil veil = dialog.Veil;
            said["veiled"] = veil != null;
            if (veil == null) return said;
            IntPtr v = veil.Handle;
            said["visible"] = CardNative.IsWindowVisible(v);
            said["owner"] = CardNative.GetWindow(v, CardNative.GW_OWNER) == owner.Handle;
            said["over"] = CardNative.WindowRect(v) == CardNative.Shown(owner.Handle);
            said["veilRect"] = CardNative.Box(CardNative.WindowRect(v));
            said["ownerRect"] = CardNative.Box(CardNative.Shown(owner.Handle));
            int ex = CardNative.GetWindowLong(v, CardNative.GWL_EXSTYLE);
            said["layered"] = (ex & 0x00080000) != 0;
            said["through"] = (ex & 0x00000020) != 0;
            said["noActivate"] = (ex & 0x08000000) != 0;
            said["hit"] = (double)CardNative.SendMessage(v, 0x0084, IntPtr.Zero, IntPtr.Zero).ToInt64();
            said["mouseActivate"] = (double)CardNative.SendMessage(v, 0x0021, owner.Handle, IntPtr.Zero).ToInt64();
            said["underDialog"] = CardNative.Under(dialog.Handle, v, owner.Handle);
            said["overOwner"] = CardNative.Under(v, owner.Handle, IntPtr.Zero);
            said["region"] = CardNative.HasRegion(v);
            said["shaped"] = veil.Shaped;
            said["full"] = (double)veil.Full;
            said["colour"] = veil.Colour.ToArgb() == DialogVeil.Ink().ToArgb();
            said["alpha"] = (double)veil.Alpha;
            said["foreground"] = CardNative.GetForegroundWindow() == v;
            return said;
        }

        // A part whose paint is slow after its first (the Timeline's list, measured live: re-check 10).
        sealed class SlowPanel : Panel
        {
            int paints;
            protected override void OnPaint(PaintEventArgs e)
            {
                base.OnPaint(e);
                if (paints++ >= 1) Thread.Sleep(150);
            }
        }

        static Dictionary<string, object> Scene(bool region, bool contrast, bool still)
        {
            return Scene(region, contrast, still, false);
        }

        static Dictionary<string, object> Scene(bool region, bool contrast, bool still, bool slow)
        {
            var said = new Dictionary<string, object>();
            bool was = Palette.Contrast;
            Palette.Contrast = contrast;
            try
            {
                Form owner = Owner(region);
                said["ownerRegion"] = CardNative.HasRegion(owner.Handle);
                SoftDialog dialog = Plain("A dialog over its owner");
                if (slow) dialog.Controls.Add(new SlowPanel { Bounds = new Rectangle(16, 16, 200, 80) });
                dialog.Owner = owner;
                IntPtr h = dialog.Handle;
                CardNative.ShowWindow(h, CardNative.SW_SHOWNOACTIVATE);
                // As it is shown, before any message is handed out: the veil on and painted at its fullest, the dialog
                // still held off the screen until it has painted.
                said["first"] = (double)(dialog.Veil == null ? -1 : dialog.Veil.Alpha);
                said["veilOnFirst"] = dialog.Veil != null && CardNative.IsWindowVisible(dialog.Veil.Handle);
                said["cloakedFirst"] = CardNative.Cloaked(h);
                said["opensWithFade"] = dialog.OpensWithFade;
                // Its opening, sampled every few milliseconds: when it is first seen (uncloaked), at what alpha, with the
                // veil on or not, and how its alpha goes from there.
                var clock = System.Diagnostics.Stopwatch.StartNew();
                double seenAt = -1, opaqueAt = -1, alphaSeen = -1, last = -1, visibleAt = -1, alphaVisible = -1;
                bool rising = true, veilAtSeen = false, paintedAtVisible = false;
                while (clock.ElapsedMilliseconds < 700)
                {
                    Application.DoEvents();
                    bool cloaked = CardNative.Cloaked(h);
                    int alpha = dialog.FadeAlpha;
                    double now = clock.Elapsed.TotalMilliseconds;
                    if (!cloaked && seenAt < 0)
                    {
                        seenAt = now;
                        alphaSeen = alpha;
                        veilAtSeen = dialog.Veil != null && CardNative.IsWindowVisible(dialog.Veil.Handle);
                    }
                    if (seenAt >= 0 && alpha > 0 && visibleAt < 0)
                    {
                        // Its first alpha above zero: the first frame of it anyone can see.
                        visibleAt = now;
                        alphaVisible = alpha;
                        paintedAtVisible = dialog.RepaintedBeforeVisible;
                    }
                    if (seenAt >= 0)
                    {
                        if (alpha < last) rising = false;
                        last = alpha;
                        if (alpha >= 255 && opaqueAt < 0) opaqueAt = now;
                    }
                    Thread.Sleep(3);
                }
                said["alphaSeen"] = alphaSeen;
                said["alphaVisible"] = alphaVisible;
                said["visibleToOpaque"] = opaqueAt < 0 || visibleAt < 0 ? -1 : opaqueAt - visibleAt;
                said["paintedAtVisible"] = paintedAtVisible;
                // v0.6.24 final: from the moment it came on the screen to the one it was opaque, as the dialog recorded
                // them. Read from out here, on the dialog's own thread, the moment came only once the repaint after the
                // last step had run - about 1 run in 7, 150 ms late for a slow paint (dev CI 44753147128) - kept for
                // the record as polledSeenToOpaque.
                said["seenToOpaque"] = dialog.SeenToOpaque;
                said["polledSeenToOpaque"] = opaqueAt < 0 || seenAt < 0 ? -1 : opaqueAt - seenAt;
                said["rising"] = rising;
                said["veilAtSeen"] = veilAtSeen;
                said["layeredAfter"] = (CardNative.GetWindowLong(h, CardNative.GWL_EXSTYLE) & 0x00080000) != 0;
                CardNative.Pump(5);
                said["cloakedAfter"] = CardNative.Cloaked(h);
                said["paintedBeforeSeen"] = dialog.PaintedBeforeSeen;
                said["open"] = Veiled(dialog, owner);
                IntPtr veil = dialog.Veil == null ? IntPtr.Zero : dialog.Veil.Handle;
                if (still)
                {
                    // A dialog opened from this one dims this one, and this one's veil stays where it was.
                    SoftDialog inner = Plain("A dialog over a dialog");
                    inner.Owner = dialog;
                    IntPtr i = inner.Handle;
                    CardNative.ShowWindow(i, CardNative.SW_SHOWNOACTIVATE);
                    CardNative.Pump(20);
                    said["inner"] = Veiled(inner, dialog);
                    said["outerKept"] = CardNative.IsWindowVisible(veil);
                    IntPtr innerVeil = inner.Veil == null ? IntPtr.Zero : inner.Veil.Handle;
                    inner.Close();
                    CardNative.Pump(5);
                    said["innerGone"] = innerVeil != IntPtr.Zero && !CardNative.IsWindow(innerVeil);
                    inner.Dispose();
                }
                dialog.Close();
                CardNative.Pump(5);
                said["gone"] = veil == IntPtr.Zero || !CardNative.IsWindow(veil);
                said["cleared"] = dialog.Veil == null;
                dialog.Dispose();
                owner.Close();
                owner.Dispose();
            }
            finally { Palette.Contrast = was; }
            return said;
        }

        static Dictionary<string, object> Veils()
        {
            var said = new Dictionary<string, object>();
            bool reduce = Soft.ReduceMotionSetting;
            Func<bool> animates = Soft.WindowsAnimates;
            try
            {
                // Motion allowed by the probe itself, through the switch the window reads (Soft.ReduceMotion: this
                // product's setting and Windows' animation effects): the CI's runners have Windows' animation off, and
                // the veil (rightly) came at its fullest at once there (dev CI 43945024319).
                Soft.ReduceMotionSetting = false;
                Soft.WindowsAnimates = delegate { return true; };
                said["moving"] = Scene(false, false, true);
                said["region"] = Scene(true, false, false);
                // Windows' animation effects off, as on a runner: no fade.
                Soft.WindowsAnimates = delegate { return false; };
                said["windowsStill"] = Scene(false, false, false);
                // This product's own setting to reduce motion: no fade.
                Soft.WindowsAnimates = delegate { return true; };
                Soft.ReduceMotionSetting = true;
                said["still"] = Scene(false, false, false);
                // The dark theme: a stronger veil (DialogVeil.DarkStrength), of the dark shadow's ink.
                Soft.ReduceMotionSetting = false;
                Palette.Adopt("dark");
                said["dark"] = Scene(false, false, false);
                said["darkInk"] = DialogVeil.Ink().ToArgb() == Tokens.ShadowDark.ToArgb();
                Palette.Adopt("light");
                said["slow"] = Scene(false, false, false, true);
            }
            finally
            {
                Soft.ReduceMotionSetting = reduce;
                Soft.WindowsAnimates = animates;
            }
            return said;
        }
    }

}
"""


@unittest.skipUnless(os.name == "nt" and CSC.is_file(), "needs Windows and the in-box C# compiler")
class DialogCardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(prefix="car-dialog-card-")
        work = Path(cls.folder.name)
        probe = work / "DialogCardProbe.cs"
        probe.write_text(PROBE, encoding="utf-8")
        exe = work / "DialogCard.exe"
        built = subprocess.run([str(CSC), "/nologo", "/target:winexe", "/platform:x64", "/out:" + str(exe),
                                "/main:CodexAutoResume.DialogCardProbe", "/win32manifest:" + str(ROOT / "src" / "gui" / "app.manifest"),
                                "/reference:System.dll", "/reference:System.Drawing.dll", "/reference:System.Windows.Forms.dll",
                                *[str(path) for path in guiscan.sources()], str(probe)],
                               capture_output=True, timeout=600, creationflags=NO_WINDOW)
        cls.failure = None if built.returncode == 0 else built.stdout.decode("mbcs", "replace")[-3000:]
        cls.answer = {}
        if cls.failure is None:
            out = work / "out.json"
            environment = dict(os.environ, CODEX_HOME=str(work / "no-codex"), LOCALAPPDATA=str(work / "no-local"))
            environment.pop("CODEX_AR_STILL_READY", None)
            done = subprocess.run([str(exe), str(out)], capture_output=True, timeout=300,
                                  creationflags=NO_WINDOW, env=environment)
            cls.answer = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
            if done.returncode != 0 or "error" in cls.answer or not cls.answer:
                cls.failure = "the probe failed (exit %d): %s" % (done.returncode, cls.answer.get("error"))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def setUp(self):
        if self.failure:
            self.fail(self.failure)

    def test_the_veil_is_on_before_the_dialog_is_seen(self):
        """Live re-check 7: a fade timed on the dialog's thread came on 130-283 ms after the dialog's first frame, in one
        step. The veil is on, painted, as the dialog is shown (v0.6.26: at the dialog's own alpha, audit D9) - motion allowed or not, Windows' animation on
        (Soft.WindowsAnimates, as the probe sets it) or off - and the dialog is held off the screen until it has painted."""
        for scene in ("moving", "windowsStill", "still", "dark"):
            with self.subTest(scene=scene):
                said = self.answer["veil"][scene]
                # v0.6.26 (audit D9): with the dialog's own fade - clear as a dialog that fades in is first shown, at its
                # fullest at once where it does not fade.
                self.assertEqual(said["first"], 0 if said["opensWithFade"] else said["open"]["full"], "with the dialog's fade")
                self.assertTrue(said["veilOnFirst"], "on the screen as the dialog is shown")
                self.assertTrue(said["cloakedFirst"], "the dialog is held off the screen until it has painted")
                self.assertFalse(said["cloakedAfter"], "and comes on once it has")
                # Re-check 9: the whole of it painted again, invalidated and updated, before DWM lets it be seen.
                self.assertTrue(said["paintedBeforeSeen"], "everything in it painted before it is seen")

    def test_a_dialog_fades_in_from_clear_once_painted_and_only_where_motion_is_allowed(self):
        """v0.6.24-beta.3 (the maintainer, 2026-11-17, "우리 거로 하자"): its own fade in, not Windows' transition. Painted while
        held off the screen, it is first seen at (near) zero alpha with the veil already on, and rises - never falling - to
        opaque over brand's transition (160 ms); then it is an ordinary window again. With motion reduced (this product's
        setting, Windows' animations off) it is opaque as it is first seen, and never layered."""
        transition = 160
        for scene in ("moving", "region", "dark", "slow"):
            with self.subTest(scene=scene):
                said = self.answer["veil"][scene]
                self.assertTrue(said["opensWithFade"])
                self.assertTrue(0 <= said["alphaSeen"] <= 40, "first seen nearly clear, at %s" % said["alphaSeen"])
                self.assertTrue(said["veilAtSeen"], "the veil on no later than its first frame")
                self.assertTrue(said["rising"], "its alpha only rises")
                self.assertTrue(transition * 0.5 <= said["seenToOpaque"] <= transition + 300,
                                "opaque %.0f ms after it is first seen" % said["seenToOpaque"])
                self.assertFalse(said["layeredAfter"], "an ordinary window once opaque")
                # Re-check 10: never seen at any alpha before its whole paint - painted whole again, and that picture
                # handed to DWM, before its first alpha above zero.
                self.assertTrue(said["paintedAtVisible"], "painted whole before its first visible frame")
        for scene in ("windowsStill", "still"):
            with self.subTest(scene=scene):
                said = self.answer["veil"][scene]
                self.assertFalse(said["opensWithFade"])
                self.assertEqual(said["alphaSeen"], 255, "no fade with motion off: opaque at once")
                self.assertFalse(said["layeredAfter"])

    def test_a_dialog_slow_to_paint_still_fades_from_near_clear(self):
        """Re-check 10: the Timeline's first visible frame was already at 63-98 %, as its repaint took most of the fade's
        time. The fade's clock starts once it is painted, at its first step, and a step never jumps more than two frames'
        time: its first visible alpha is low and it takes about the transition to come."""
        said = self.answer["veil"]["slow"]
        self.assertTrue(0 < said["alphaVisible"] <= 0.65 * 255, "first seen at %s of 255" % said["alphaVisible"])
        self.assertGreaterEqual(said["visibleToOpaque"], 50, "and fades, over %.0f ms" % said["visibleToOpaque"])


class SourceTests(unittest.TestCase):
    def test_the_page_and_actions_belong_to_one_card(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('tree.add(card, column().grow(1), None).unwrap()', source)
        self.assertIn('let foot = tree.add(card, style, None).unwrap();', source)
        self.assertIn('accept = Some(add(&mut tree, foot, Style::default(), affirm));', source)
        self.assertIn('cancel = Some(add(&mut tree, foot, Style::default(), dismiss));', source)
        self.assertIn('start: dips(available - a),', source)

    def test_no_spare_buttons_and_close_cancels(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('Answer::Notice | Answer::Page { .. } => {}', source)
        source = (ROOT / "src/rust/crates/car-ui/src/dialog/orders.rs").read_text(encoding="utf-8")
        self.assertIn('Close if !prior.child => Some(Outcome::Cancel),', source)

    def test_the_veil_matches_the_owner_and_contrast_setting(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('Appearance::Contrast(_) => return None,', source)
        self.assertIn('Appearance::Dark => (0.32_f64, Token::ShadowDark),', source)
        self.assertIn('Appearance::Light => (0.20, Token::Ink),', source)
        self.assertIn('shade(bytes, (at.w, at.h), owner.dpi().scale(), theme, corner, ink)', source)
