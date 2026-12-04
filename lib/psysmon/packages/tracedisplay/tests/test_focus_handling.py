# LICENSE
#
# This file is part of pSysmon.
#
# If you use pSysmon in any program or publication, please inform and
# acknowledge its author Stefan Mertl (stefan@mertl-research.at).
#
# pSysmon is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

import logging
import unittest
from unittest.mock import patch, MagicMock

import wx

import psysmon.gui.docking_frame as docking_frame
import psysmon.gui.bricks as bricks
import psysmon.gui.util as gui_util
import psysmon.gui.view.plotpanel as plotpanel
from psysmon.gui.docking_frame import DockingFrame


class MockKeyEvent(object):
    def __init__(self, key_code, shift=False, ctrl=False, alt=False, cmd=False):
        self._key_code = key_code
        self._shift = shift
        self._ctrl = ctrl
        self._alt = alt
        self._cmd = cmd
        self.skipped = False
        self.skip_calls = []
        self.next_event_allowed = False

    def GetKeyCode(self):
        return self._key_code

    def ShiftDown(self):
        return self._shift

    def ControlDown(self):
        return self._ctrl

    def AltDown(self):
        return self._alt

    def CmdDown(self):
        return self._cmd

    def Skip(self, skip=True):
        self.skipped = skip
        self.skip_calls.append(skip)

    def DoAllowNextEvent(self):
        self.next_event_allowed = True


class DummyDockingFrame(object):
    def __init__(self):
        self.logger = logging.getLogger('test.docking_frame')
        self.accelerator_table = object()
        self._accelerator_table_active = True
        self.set_accel_calls = []
        self.focused_widget = None

    def SetAcceleratorTable(self, table):
        self.set_accel_calls.append(table)

    def deactivate_accelerator_table(self):
        return DockingFrame.deactivate_accelerator_table(self)

    def activate_accelerator_table(self):
        return DockingFrame.activate_accelerator_table(self)

    def is_input_control_focused(self, include_list_controls=False):
        return DockingFrame.is_input_control_focused(
            self, include_list_controls=include_list_controls)

    def _is_panel_toggle_chord(self, event):
        return DockingFrame._is_panel_toggle_chord(self, event)

    def _on_docking_char_hook(self, event):
        return DockingFrame._on_docking_char_hook(self, event)

    def on_set_focus(self, event):
        return DockingFrame.on_set_focus(self, event)


class _DummyWidget(object):
    def __init__(self, parent=None):
        self._parent = parent

    def GetParent(self):
        return self._parent


class FloatTextCtrl(_DummyWidget):
    pass


class FloatSpin(_DummyWidget):
    pass


class MaskedTextCtrl(_DummyWidget):
    pass


class DatePickerCtrl(_DummyWidget):
    pass


class PlotPanelCanvas(_DummyWidget):
    pass


class FocusHandlingTestCase(unittest.TestCase):

    def test_char_hook_input_focused_allows_native_delivery(self):
        frame = DummyDockingFrame()
        focused = FloatTextCtrl()

        native_events = [
            MockKeyEvent(wx.WXK_LEFT),
            MockKeyEvent(wx.WXK_RIGHT),
            MockKeyEvent(wx.WXK_LEFT, shift=True),
            MockKeyEvent(wx.WXK_RIGHT, shift=True),
            MockKeyEvent(wx.WXK_LEFT, ctrl=True),
            MockKeyEvent(wx.WXK_RIGHT, ctrl=True),
            MockKeyEvent(wx.WXK_LEFT, alt=True),
            MockKeyEvent(wx.WXK_RIGHT, alt=True),
            MockKeyEvent(wx.WXK_UP),
            MockKeyEvent(wx.WXK_DOWN),
            MockKeyEvent(ord('+')),
            MockKeyEvent(ord('-')),
            MockKeyEvent(wx.WXK_SPACE),
            MockKeyEvent(ord('r')),
            MockKeyEvent(ord('n')),
            MockKeyEvent(ord('m')),
            MockKeyEvent(ord('z')),
            MockKeyEvent(ord('Z'), shift=True),
            MockKeyEvent(ord('Z'), ctrl=True),
            MockKeyEvent(ord('Z'), ctrl=True, shift=True),  # Redo
            MockKeyEvent(ord('A'), ctrl=True),
            MockKeyEvent(ord('C'), ctrl=True),
            MockKeyEvent(ord('V'), ctrl=True),
            MockKeyEvent(ord('X'), ctrl=True),
            MockKeyEvent(ord('Y'), ctrl=True),
            # AltGr combinations on European keyboards (Ctrl+Alt)
            MockKeyEvent(ord('R'), ctrl=True, alt=True),
            MockKeyEvent(ord('2'), ctrl=True, alt=True),
        ]

        with patch('wx.Window.FindFocus', return_value=focused):
            for evt in native_events:
                frame._on_docking_char_hook(evt)
                self.assertFalse(frame._accelerator_table_active)
                self.assertTrue(evt.next_event_allowed,
                                f"Expected DoAllowNextEvent for key={evt.GetKeyCode()}")
                self.assertFalse(evt.skipped,
                                 f"Expected no Skip for key={evt.GetKeyCode()}")

    def test_char_hook_input_focused_allows_panel_toggle_chords(self):
        frame = DummyDockingFrame()
        focused = FloatTextCtrl()

        toggle_events = [
            MockKeyEvent(ord('R'), alt=True),
            MockKeyEvent(ord('r'), alt=True),
            MockKeyEvent(ord('D'), alt=True),
            MockKeyEvent(ord('Z'), alt=True),
            MockKeyEvent(ord('S'), alt=True),
            MockKeyEvent(ord('E'), alt=True),
            MockKeyEvent(ord('R'), ctrl=True),
            MockKeyEvent(ord('D'), ctrl=True),
            MockKeyEvent(ord('S'), ctrl=True),
            MockKeyEvent(ord('E'), ctrl=True),
            MockKeyEvent(ord('P'), ctrl=True),
        ]

        with patch('wx.Window.FindFocus', return_value=focused):
            for evt in toggle_events:
                frame._on_docking_char_hook(evt)
                self.assertFalse(frame._accelerator_table_active)
                self.assertTrue(evt.skipped,
                                f"Expected Skip for toggle chord key={evt.GetKeyCode()}")
                self.assertFalse(evt.next_event_allowed)

    def test_char_hook_canvas_focused_activates_accelerators(self):
        frame = DummyDockingFrame()
        frame._accelerator_table_active = False
        canvas = PlotPanelCanvas()

        with patch('wx.Window.FindFocus', return_value=canvas):
            evt = MockKeyEvent(wx.WXK_RIGHT)
            frame._on_docking_char_hook(evt)
            self.assertTrue(frame._accelerator_table_active)
            self.assertTrue(evt.skipped)
            self.assertFalse(evt.next_event_allowed)

    def test_is_input_control_focused_classification(self):
        frame = DummyDockingFrame()

        # Mock instances of real wx types without requiring a live X display
        text_ctrl = MagicMock(spec=wx.TextCtrl)
        text_ctrl.GetParent.return_value = None
        spin_ctrl = MagicMock(spec=wx.SpinCtrl)
        spin_ctrl.GetParent.return_value = None
        combo_box = MagicMock(spec=wx.ComboBox)
        combo_box.GetParent.return_value = None
        button = MagicMock(spec=wx.Button)
        button.GetParent.return_value = FloatSpin()
        static_text = MagicMock(spec=wx.StaticText)
        static_text.GetParent.return_value = None
        checkbox = MagicMock(spec=wx.CheckBox)
        checkbox.GetParent.return_value = None
        choice = MagicMock(spec=wx.Choice)
        choice.GetParent.return_value = None
        listbox = MagicMock(spec=wx.ListBox)
        listbox.GetParent.return_value = None

        # Child of composite DatePickerCtrl
        picker_child = _DummyWidget(parent=DatePickerCtrl())

        true_cases = [
            text_ctrl,
            spin_ctrl,
            combo_box,
            FloatTextCtrl(),
            MaskedTextCtrl(),
            DatePickerCtrl(),
            picker_child,
        ]
        for widget in true_cases:
            with patch('wx.Window.FindFocus', return_value=widget):
                self.assertTrue(frame.is_input_control_focused(),
                                f"Expected True for {type(widget).__name__}")

        false_cases = [None, button, static_text, checkbox, PlotPanelCanvas()]
        for widget in false_cases:
            with patch('wx.Window.FindFocus', return_value=widget):
                self.assertFalse(frame.is_input_control_focused(),
                                 f"Expected False for {type(widget).__name__}")
                self.assertFalse(frame.is_input_control_focused(include_list_controls=True),
                                 f"Expected False (list mode) for {type(widget).__name__}")

        # List/Choice controls: False for horizontal nav, True when include_list_controls=True
        for widget in (choice, listbox):
            with patch('wx.Window.FindFocus', return_value=widget):
                self.assertFalse(frame.is_input_control_focused(include_list_controls=False))
                self.assertTrue(frame.is_input_control_focused(include_list_controls=True))

    def test_char_hook_list_control_protects_vertical_and_space_only(self):
        frame = DummyDockingFrame()
        choice = MagicMock(spec=wx.Choice)
        choice.GetParent.return_value = None

        with patch('wx.Window.FindFocus', return_value=choice):
            # Up/Down/Space stay inside Choice widget
            for key in (wx.WXK_UP, wx.WXK_DOWN, wx.WXK_SPACE):
                evt = MockKeyEvent(key)
                frame._on_docking_char_hook(evt)
                self.assertTrue(evt.next_event_allowed)
                self.assertFalse(evt.skipped)

            # Left/Right still pan seismogram
            evt_right = MockKeyEvent(wx.WXK_RIGHT)
            frame._on_docking_char_hook(evt_right)
            self.assertTrue(frame._accelerator_table_active)
            self.assertTrue(evt_right.skipped)
            self.assertFalse(evt_right.next_event_allowed)

    def test_accelerator_table_toggling_is_idempotent(self):
        frame = DummyDockingFrame()
        frame._accelerator_table_active = True

        # Repeated deactivations only call SetAcceleratorTable once
        frame.deactivate_accelerator_table()
        frame.deactivate_accelerator_table()
        frame.deactivate_accelerator_table()
        self.assertEqual(len(frame.set_accel_calls), 1)
        self.assertIs(frame.set_accel_calls[0], wx.NullAcceleratorTable)
        self.assertFalse(frame._accelerator_table_active)

        # Repeated activations only call SetAcceleratorTable once
        frame.activate_accelerator_table()
        frame.activate_accelerator_table()
        frame.activate_accelerator_table()
        self.assertEqual(len(frame.set_accel_calls), 2)
        self.assertIs(frame.set_accel_calls[1], frame.accelerator_table)
        self.assertTrue(frame._accelerator_table_active)

        # Safe no-op when accelerator_table is not initialized yet
        frame2 = DummyDockingFrame()
        frame2.accelerator_table = None
        frame2._accelerator_table_active = False
        frame2.activate_accelerator_table()
        self.assertEqual(len(frame2.set_accel_calls), 0)
        self.assertFalse(frame2._accelerator_table_active)

    def test_on_set_focus_respects_input_control_focus(self):
        frame = DummyDockingFrame()
        frame._accelerator_table_active = False

        class DummyFocusEvent(object):
            def __init__(self):
                self.resumed = None
                self.skipped = False

            def ResumePropagation(self, level):
                self.resumed = level

            def Skip(self):
                self.skipped = True

        # When text control has focus, on_set_focus must NOT re-activate accelerators
        with patch('wx.Window.FindFocus', return_value=FloatTextCtrl()):
            evt = DummyFocusEvent()
            frame.on_set_focus(evt)
            self.assertFalse(frame._accelerator_table_active)
            self.assertTrue(evt.skipped)

        # When canvas has focus, on_set_focus DOES re-activate accelerators
        with patch('wx.Window.FindFocus', return_value=PlotPanelCanvas()):
            evt = DummyFocusEvent()
            frame.on_set_focus(evt)
            self.assertTrue(frame._accelerator_table_active)
            self.assertTrue(evt.skipped)

    def test_find_docking_frame_docked_and_floating(self):
        frame = DummyDockingFrame()

        # Docked hierarchy: child -> panel -> frame
        panel = _DummyWidget(parent=frame)
        child = _DummyWidget(parent=panel)
        self.assertIs(gui_util.find_docking_frame(child), frame)

        # Floating AUI hierarchy: child -> floating_frame (GetOwnerManager -> mgr -> frame)
        mgr = MagicMock()
        mgr.GetManagedWindow.return_value = frame

        class DummyFloatingFrame(_DummyWidget):
            def GetOwnerManager(self):
                return mgr

        floating = DummyFloatingFrame(parent=None)
        floating_child = _DummyWidget(parent=floating)
        self.assertIs(gui_util.find_docking_frame(floating_child), frame)

        # Orphan widget returns None
        orphan = _DummyWidget(parent=None)
        self.assertIsNone(gui_util.find_docking_frame(orphan))

    def test_extend_floatspin_valid_keycodes(self):
        class DummyFloatSpin(object):
            def __init__(self):
                self._validkeycode = [45, 46, wx.WXK_LEFT, wx.WXK_RIGHT]

        ctrl = DummyFloatSpin()
        gui_util.extend_floatspin_valid_keycodes(ctrl)

        for expected in (
            wx.WXK_HOME, wx.WXK_END, wx.WXK_NUMPAD_ENTER,
            wx.WXK_NUMPAD_DECIMAL, wx.WXK_NUMPAD_SUBTRACT, wx.WXK_NUMPAD_ADD,
            wx.WXK_NUMPAD0, wx.WXK_NUMPAD9,
            1, 3, 22, 24, 26,
        ):
            self.assertIn(expected, ctrl._validkeycode)

        # Idempotent: calling twice does not duplicate entries
        count_after_first = len(ctrl._validkeycode)
        gui_util.extend_floatspin_valid_keycodes(ctrl)
        self.assertEqual(len(ctrl._validkeycode), count_after_first)

        # Safe no-op on objects without _validkeycode
        gui_util.extend_floatspin_valid_keycodes(object())

    def test_plotpanel_on_canvas_left_down(self):
        frame = DummyDockingFrame()
        frame._accelerator_table_active = False

        canvas = MagicMock()
        canvas.CanAcceptFocus.return_value = True

        panel = _DummyWidget(parent=frame)
        panel.canvas = canvas

        evt = MagicMock()

        # When another widget has focus, clicking canvas transfers focus and activates accelerators
        with patch('wx.Window.FindFocus', return_value=FloatTextCtrl()):
            plotpanel.PlotPanel.on_canvas_left_down(panel, evt)
            canvas.SetFocus.assert_called_once()
            self.assertTrue(frame._accelerator_table_active)
            evt.Skip.assert_called_once()

        # When canvas already has focus, SetFocus is NOT redundantly called
        canvas.SetFocus.reset_mock()
        evt.Skip.reset_mock()
        with patch('wx.Window.FindFocus', return_value=canvas):
            plotpanel.PlotPanel.on_canvas_left_down(panel, evt)
            canvas.SetFocus.assert_not_called()
            evt.Skip.assert_called_once()

    def test_real_wx_key_event_subclass_chaining(self):
        ''' Verify that even if a subclass CHAR_HOOK handler called event.Skip()
        before DockingFrame._on_docking_char_hook, calling Skip(False) +
        DoAllowNextEvent() cleanly prevents accelerator dispatch.
        '''
        frame = DummyDockingFrame()
        evt = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
        evt.SetKeyCode(wx.WXK_LEFT)

        # Simulate subclass on_char_hook skipping first
        evt.Skip()
        self.assertTrue(evt.GetSkipped())

        with patch('wx.Window.FindFocus', return_value=FloatTextCtrl()):
            frame._on_docking_char_hook(evt)
            self.assertFalse(evt.GetSkipped())
            self.assertTrue(evt.IsNextEventAllowed())
            self.assertFalse(frame._accelerator_table_active)

    def test_field_on_focus_handles_input_vs_button_and_checkbox(self):
        frame = DummyDockingFrame()
        field = _DummyWidget(parent=frame)

        # Focus on editable control deactivates accelerators
        text_evt = MagicMock()
        text_evt.GetWindow.return_value = FloatTextCtrl()
        bricks.Field.on_focus(field, text_evt)
        self.assertFalse(frame._accelerator_table_active)
        text_evt.Skip.assert_called_once()

        # Focus on checkbox or button re-activates accelerators
        cb_evt = MagicMock()
        cb_evt.GetWindow.return_value = MagicMock(spec=wx.CheckBox)
        bricks.Field.on_focus(field, cb_evt)
        self.assertTrue(frame._accelerator_table_active)
        cb_evt.Skip.assert_called_once()


if __name__ == '__main__':
    unittest.main()
