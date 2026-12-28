import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from gracenote_lookup.desktop import LookupWorker, MainWindow
from gracenote_lookup.runtime import runtime, RunCancelled


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        previous = vars(runtime).copy()
        self.addCleanup(lambda: vars(runtime).update(previous))

    def test_fast_updates_are_coalesced_and_final_rows_are_immutable(self):
        worker = LookupWorker({})
        snapshots, results = [], []
        worker.rows.connect(snapshots.append)
        worker.result.connect(results.append)
        rows = [{'Notes': ''} for _ in range(3000)]
        def lookup(config):
            for number in range(100):
                rows[0]['Notes'] = str(number)
                runtime.rows(rows)
            return {'found': 100}
        with patch('gracenote_lookup.automation.main', side_effect=lookup):
            with patch('gracenote_lookup.desktop.monotonic', return_value=0):
                worker.run()
        self.assertEqual(len(snapshots), 2)
        self.assertEqual(snapshots[0][0]['Notes'], '0')
        self.assertEqual(snapshots[-1][0]['Notes'], '99')
        rows[0]['Notes'] = 'changed after run'
        self.assertEqual(snapshots[-1][0]['Notes'], '99')
        self.assertEqual(results, [{'found': 100}])

    def test_stop_and_error_flush_last_rows_before_terminal_signal(self):
        for error, terminal in [(RunCancelled(), 'stopped'), (OSError('disk full'), 'failed')]:
            with self.subTest(terminal=terminal):
                worker = LookupWorker({})
                events = []
                worker.rows.connect(lambda rows: events.append(rows[0]['Notes']))
                getattr(worker, terminal).connect(lambda *args: events.append('finished'))
                def lookup(config):
                    rows = [{'Notes': 'first'}]
                    runtime.rows(rows)
                    rows[0]['Notes'] = 'last'
                    runtime.rows(rows)
                    raise error
                with patch('gracenote_lookup.automation.main', side_effect=lookup):
                    with patch('gracenote_lookup.desktop.monotonic', return_value=0):
                        worker.run()
                self.assertEqual(events, ['first', 'last', 'finished'])

    def test_choose_new_file_resets_previous_output_actions(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'new.csv'
            source.write_text('SeriesTitle,EpisodeTitle\nExample,Pilot\n')
            window = MainWindow()
            self.addCleanup(window.close)
            window.output_path = Path(folder) / 'previous.xlsx'
            window.open_output.setEnabled(True)
            window.open_report.setEnabled(True)
            window.progress.setValue(1)
            window.log.appendPlainText('Previous run')
            with patch('gracenote_lookup.desktop.QFileDialog.getOpenFileName', return_value=(str(source), '')):
                window.choose_input()
            self.assertIsNone(window.output_path)
            self.assertFalse(window.open_output.isEnabled())
            self.assertFalse(window.open_report.isEnabled())
            self.assertEqual(window.progress.value(), 0)
            self.assertFalse(window.log.toPlainText())
            self.assertEqual(len(window.all_rows), 1)

    def test_failed_save_does_not_display_subsequent_unsaved_values(self):
        worker = LookupWorker({})
        snapshots = []
        worker.rows.connect(snapshots.append)
        def lookup(config):
            rows = [{'Notes': 'first checkpoint'}]
            runtime.rows(rows)
            rows[0]['Notes'] = 'last saved checkpoint'
            runtime.rows(rows)
            rows[0]['Notes'] = 'unsaved change'
            raise OSError('disk full')
        with patch('gracenote_lookup.automation.main', side_effect=lookup):
            with patch('gracenote_lookup.desktop.monotonic', return_value=0):
                worker.run()
        self.assertEqual(snapshots[-1][0]['Notes'], 'last saved checkpoint')


if __name__ == '__main__':
    unittest.main()
