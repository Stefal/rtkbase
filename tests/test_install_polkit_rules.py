"""Run the installer with an isolated dpkg database and inert system commands."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'tools/install_polkit_rules.sh'


@unittest.skipUnless(shutil.which("dpkg-query") and shutil.which("bash"),
                     "requires Debian dpkg-query and bash")
class PolkitInstallation(unittest.TestCase):
    needs_install = (None, 'unknown ok not-installed', 'deinstall ok config-files',
                     'install ok unpacked', 'install ok half-configured')

    def run_installer(self, status, install_result=0, query_result=0):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bindir = root / 'bin'
            bindir.mkdir()
            # Only allow the utilities the helper needs, even if a stub is missing.
            for name in ('bash', 'dirname', 'grep'):
                (bindir / name).symlink_to(shutil.which(name))
            database = root / 'dpkg'
            database.mkdir()
            record = '' if status is None else (
                'Package: polkitd\nStatus: ' + status + '\n'
                'Architecture: all\nVersion: 1\nDescription: test fixture\n\n')
            (database / 'status').write_text(record)
            log = root / 'actions'
            commands = {
                'apt-cache': '#!/bin/sh\necho "Package: polkitd"\n',
                'dpkg-query': ('#!/bin/sh\n"' + shutil.which('dpkg-query') +
                               '" --admindir="$TEST_DPKG" "$@"\n'
                               'rc=$?\necho "$rc" > "$TEST_QUERY"\nexit "$rc"\n'),
                'apt-get': ('#!/bin/sh\necho "apt-get $*" >> "$TEST_ACTIONS"\n'
                            'exit ' + str(install_result) + '\n'),
                'cp': '#!/bin/sh\necho rules >> "$TEST_ACTIONS"\n',
                'groupadd': '#!/bin/sh\necho group >> "$TEST_ACTIONS"\n',
                'usermod': '#!/bin/sh\necho user >> "$TEST_ACTIONS"\n',
            }
            for name, content in commands.items():
                executable = bindir / name
                executable.write_text(content)
                executable.chmod(0o755)
            query = root / 'query'
            env = dict(PATH=str(bindir), HOME=str(root), LC_ALL='C',
                       TEST_DPKG=str(database), TEST_ACTIONS=str(log), TEST_QUERY=str(query))
            result = subprocess.run(['bash', str(SCRIPT), 'test-user'], env=env,
                                    cwd=root, capture_output=True, text=True, timeout=5)
            self.assertEqual(int(query.read_text()), 1 if status is None else query_result)
            actions = log.read_text().splitlines() if log.exists() else []
            return result, actions

    def test_missing_removed_or_incomplete_packages_are_installed(self):
        for status in self.needs_install:
            with self.subTest(status=status):
                result, actions = self.run_installer(status)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(actions, ['apt-get -y install polkitd', 'rules', 'group', 'user'])

    def test_installed_package_is_not_reinstalled(self):
        for status in ('install ok installed', 'hold ok installed'):
            with self.subTest(status=status):
                result, actions = self.run_installer(status)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(actions, ['rules', 'group', 'user'])

    def test_failed_install_stops_before_system_changes(self):
        for status in self.needs_install:
            with self.subTest(status=status):
                result, actions = self.run_installer(status, install_result=100)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(actions, ['apt-get -y install polkitd'])

    def test_invalid_database_and_failed_install_stop_before_system_changes(self):
        result, actions = self.run_installer('broken', install_result=100, query_result=2)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(actions, ['apt-get -y install polkitd'])


if __name__ == '__main__':
    unittest.main()
