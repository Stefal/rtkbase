"""Exercise install.sh without installing packages or changing system files."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


INSTALLER = Path(__file__).resolve().parents[1] / 'tools/install.sh'


class RequirementsTest(unittest.TestCase):
    def run_requirements(self, helper_status):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tools = root / 'tools'
            tools.mkdir()
            bin_dir = root / 'bin'
            bin_dir.mkdir()

            # Keep only these utilities and inert stand-ins on the installer's PATH.
            for name in ('bash', 'awk', 'getopt'):
                (bin_dir / name).symlink_to(shutil.which(name))
            for name in ('sudo', 'apt-get', 'mkdir', 'cp', 'udevadm'):
                (bin_dir / name).symlink_to(shutil.which('true'))

            scripts = {
                bin_dir / 'df': 'echo "Filesystem Size Used Available"\necho "test 900000 0 900000"',
                bin_dir / 'uname': 'echo aarch64',
                tools / 'install_polkit_rules.sh': 'echo "polkit $1" >> events\nexit "$HELPER_STATUS"',
            }
            for path, script in scripts.items():
                path.write_text('#!/bin/sh\n' + script + '\n')
                path.chmod(0o700)
            (tools / 'opizero_temp_offset.sh').write_text('echo temperature >> events\n')

            result = subprocess.run(
                ['bash', str(INSTALLER), '--user', 'test-user', '--rtkbase-requirements'],
                env=dict(PATH=str(bin_dir), HOME=tmp, rtkbase_path=tmp,
                         HELPER_STATUS=str(helper_status)),
                cwd=root, capture_output=True, text=True, timeout=5)
            return result, (root / 'events').read_text().splitlines()

    def test_polkit_failure_stops_requirements(self):
        result, events = self.run_requirements(1)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events, ['polkit test-user'])

    def test_polkit_success_continues_requirements(self):
        result, events = self.run_requirements(0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['polkit test-user', 'temperature'])


if __name__ == '__main__':
    unittest.main()
