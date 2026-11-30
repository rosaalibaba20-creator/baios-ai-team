import subprocess
import unittest
from pathlib import Path

class WatchdogInstallerTests(unittest.TestCase):
    def test_shell_syntax(self):
        script=Path(__file__).resolve().parents[1]/"ops/watchdog/install-observe-only.sh"
        subprocess.run(["bash","-n",str(script)],check=True)
    def test_observe_only_unit_no_credentials_or_dispatch(self):
        root=Path(__file__).resolve().parents[1]/"ops/watchdog"
        text=(root/"baios-watchdog.service").read_text()
        self.assertIn("ExecStart=/usr/bin/python3 /opt/baios-watchdog/scheduler_watchdog.py\n",text)
        for forbidden in ("--dispatch","EnvironmentFile=","BAIOS_WATCHDOG_TOKEN"):
            self.assertNotIn(forbidden,text)
    def test_installer_requires_explicit_flag(self):
        script=Path(__file__).resolve().parents[1]/"ops/watchdog/install-observe-only.sh"
        result=subprocess.run(["bash",str(script)],capture_output=True,text=True)
        self.assertEqual(result.returncode,2)
