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

from obspy.core import UTCDateTime
import wx
from wx import DateTime


def wxdate2pydate(date):
    if date is None:
        return None

    assert isinstance(date, DateTime)
    if date.IsValid():
        ymd = list(map(int, date.FormatISODate().split('-')))
        return UTCDateTime(*ymd)
    else:
        return None


def pydate2wxdate(date):
    if date is None:
        return None

    assert isinstance(date, UTCDateTime)
    tt = date.timetuple()
    dmy = (tt[2], tt[1] - 1, tt[0])
    return DateTime.FromDMY(*dmy)


def find_docking_frame(window):
    ''' Find the owning DockingFrame for a widget, including inside
    undocked/floating wx.aui.AuiFloatingFrame panes.
    '''
    win = window
    visited = set()
    while win is not None and id(win) not in visited:
        visited.add(id(win))
        if (hasattr(win, 'deactivate_accelerator_table') and
                hasattr(win, 'activate_accelerator_table')):
            return win

        get_mgr = getattr(win, 'GetOwnerManager', None)
        if callable(get_mgr):
            try:
                mgr = get_mgr()
            except Exception:
                mgr = None
            if mgr is not None and hasattr(mgr, 'GetManagedWindow'):
                try:
                    managed = mgr.GetManagedWindow()
                except Exception:
                    managed = None
                if (managed is not None and
                        hasattr(managed, 'deactivate_accelerator_table') and
                        hasattr(managed, 'activate_accelerator_table')):
                    return managed

        get_parent = getattr(win, 'GetParent', None)
        if callable(get_parent):
            try:
                win = get_parent()
            except Exception:
                break
        else:
            break

    return None


def extend_floatspin_valid_keycodes(ctrl):
    ''' Extend a wx.lib.agw.floatspin.FloatSpin control's _validkeycode list
    so Home/End, numpad keys, and standard Ctrl+A/C/V/X/Z editing keys are
    not swallowed by FloatSpin.OnChar.
    '''
    valid = getattr(ctrl, '_validkeycode', None)
    if valid is None:
        return

    extra_codes = [
        wx.WXK_HOME,
        wx.WXK_END,
        wx.WXK_NUMPAD_ENTER,
        wx.WXK_NUMPAD_DECIMAL,
        wx.WXK_NUMPAD_SUBTRACT,
        wx.WXK_NUMPAD_ADD,
        wx.WXK_NUMPAD0,
        wx.WXK_NUMPAD1,
        wx.WXK_NUMPAD2,
        wx.WXK_NUMPAD3,
        wx.WXK_NUMPAD4,
        wx.WXK_NUMPAD5,
        wx.WXK_NUMPAD6,
        wx.WXK_NUMPAD7,
        wx.WXK_NUMPAD8,
        wx.WXK_NUMPAD9,
        # ASCII control codes for Ctrl+A, Ctrl+C, Ctrl+V, Ctrl+X, Ctrl+Z
        1, 3, 22, 24, 26,
    ]
    for code in extra_codes:
        if code not in valid:
            valid.append(code)

