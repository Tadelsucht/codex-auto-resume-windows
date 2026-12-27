"""Small compiler inputs for the source reader and job cache. No application is started."""
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import guiscan


def setUpModule():
    scratch = tempfile.TemporaryDirectory(prefix="gui-inputs-")
    unittest.addModuleCleanup(scratch.cleanup)
    root = Path(scratch.name)
    directory = root / "fixture"
    directory.mkdir()
    files = {
        "Entry.cs": "internal class Ground\n    {\n        public static void Main() { }\n    }",
        "Frame.cs": "internal partial class SettingsForm\n    {\n        private void BuildFooter() { }\n    }",
        "Page.cs": "internal partial class SettingsForm\n    {\n        private void LoadPage() { }\n    }",
        "Host.cs": "internal class Host { }",
    }
    for name, body in files.items():
        (directory / name).write_text("namespace Example\n{\n    " + body + "\n}\n", encoding="utf-8")
    manifest = directory / "window.sources"
    manifest.write_text("[settings]\nfixture/Entry.cs\nfixture/Frame.cs\n[dashboard]\nfixture/Page.cs\n"
                        "[installer]\n[controls]\n[generated]\n", encoding="utf-8")
    host = directory / "host.sources"
    host.write_text("[host]\nfixture/Host.cs\n", encoding="utf-8")
    patch = mock.patch.multiple(guiscan, ROOT=root, GUI=directory, MANIFEST=manifest, HOST_MANIFEST=host)
    patch.start()
    unittest.addModuleCleanup(patch.stop)
    for reader in (guiscan.groups, guiscan.read):
        reader.cache_clear()
        unittest.addModuleCleanup(reader.cache_clear)
