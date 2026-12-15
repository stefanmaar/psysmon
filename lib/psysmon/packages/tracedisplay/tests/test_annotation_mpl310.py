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
'''
Headless Matplotlib 3.10 compatibility tests for TraceDisplay / ViewNode
annotation creation, updates, and artist removal.
'''

import os
import re
import types
import unittest

import matplotlib
matplotlib.use('Agg')
from matplotlib.figure import Figure
from matplotlib.patches import Polygon, Rectangle
import numpy as np
from obspy.core import UTCDateTime

import psysmon.gui.bricks  # noqa: F401 - avoid core.plugins <-> gui.bricks cycle
from psysmon.gui.view.plotpanel import AnnotationArtist
from psysmon.gui.view.viewnode import ViewNode
from psysmon.packages.event.plugins_detect_sta_lta import DetectStaLtaView
from psysmon.packages.tracedisplay.plugins_views import (
    ArrayDemoView,
    DemoView,
    SeismogramView,
)


def _make_dummy_view(view_cls):
    '''Create a headless dummy view binding ViewNode and view_cls annotation methods.'''
    fig = Figure()
    axes = fig.add_subplot(111)
    axes.set_ylim(-10.0, 25.0)

    view = types.SimpleNamespace(
        axes = axes,
        annotation_artists = [],
    )
    view.get_annotation_artist = types.MethodType(
        ViewNode.get_annotation_artist, view
    )
    view.clear_annotation_artist = types.MethodType(
        ViewNode.clear_annotation_artist, view
    )
    if hasattr(view_cls, 'plot_annotation_vspan'):
        view.plot_annotation_vspan = types.MethodType(
            view_cls.plot_annotation_vspan, view
        )
    if hasattr(view_cls, 'plot_annotation_vline'):
        view.plot_annotation_vline = types.MethodType(
            view_cls.plot_annotation_vline, view
        )
    return view


class TestViewNodeClearAnnotationArtist(unittest.TestCase):
    '''Verify ViewNode.clear_annotation_artist works with Matplotlib 3.10 ArtistList.'''

    def test_clear_removes_line_patch_and_text_artists(self):
        view = _make_dummy_view(ViewNode)
        line = view.axes.axvline(x = 5.0)
        patch = view.axes.axvspan(10.0, 20.0)
        text = view.axes.text(10.0, 1.0, 'ev1')

        ann = AnnotationArtist(mode = 'vspan', parent_rid = '/plugin/events', key = 1)
        ann.add_artist([line, patch, text])
        view.annotation_artists.append(ann)

        self.assertEqual(len(view.axes.lines), 1)
        self.assertEqual(len(view.axes.patches), 1)
        self.assertEqual(len(view.axes.texts), 1)

        view.clear_annotation_artist(mode = 'vspan',
                                     parent_rid = '/plugin/events',
                                     key = 1)

        self.assertEqual(len(view.axes.lines), 0)
        self.assertEqual(len(view.axes.patches), 0)
        self.assertEqual(len(view.axes.texts), 0)
        self.assertEqual(len(view.annotation_artists), 0)

    def test_clear_filtered_by_mode_parent_rid_and_key(self):
        view = _make_dummy_view(ViewNode)

        ann1 = AnnotationArtist(mode = 'vspan', parent_rid = '/plugin/a', key = 1)
        ann1.add_artist([view.axes.axvspan(0.0, 5.0), view.axes.text(0.0, 1.0, 'a')])

        ann2 = AnnotationArtist(mode = 'vspan', parent_rid = '/plugin/b', key = 2)
        ann2.add_artist([view.axes.axvspan(5.0, 10.0), view.axes.text(5.0, 1.0, 'b')])

        view.annotation_artists.extend([ann1, ann2])

        view.clear_annotation_artist(mode = 'vspan', parent_rid = '/plugin/a')

        self.assertEqual(len(view.axes.patches), 1)
        self.assertEqual(len(view.axes.texts), 1)
        self.assertEqual(view.annotation_artists, [ann2])

    def test_clear_is_safe_after_axes_clear_or_already_detached(self):
        view = _make_dummy_view(ViewNode)
        line = view.axes.axvline(x = 5.0)
        patch = view.axes.axvspan(10.0, 20.0)
        text = view.axes.text(10.0, 1.0, 'ev1')

        ann = AnnotationArtist(mode = 'vspan', parent_rid = '/plugin/events', key = 1)
        ann.add_artist([line, patch, text])
        view.annotation_artists.append(ann)

        # Simulate axes.clear() detaching artists externally before cleanup.
        view.axes.clear()

        # Should not raise ValueError on already-detached artists.
        view.clear_annotation_artist(mode = 'vspan', parent_rid = '/plugin/events')
        self.assertEqual(len(view.annotation_artists), 0)


class TestPlotAnnotationVspan(unittest.TestCase):
    '''Verify plot_annotation_vspan across SeismogramView, DemoView, and ArrayDemoView.'''

    VIEW_CLASSES = (SeismogramView, DemoView, ArrayDemoView)

    def test_vspan_create_update_clear_with_float_and_string_label(self):
        for view_cls in self.VIEW_CLASSES:
            with self.subTest(view = view_cls.__name__):
                view = _make_dummy_view(view_cls)

                view.plot_annotation_vspan(
                    10.0, 20.0,
                    parent_rid = '/plugin/show_events',
                    key = 'ev1',
                    label = 'Event 1',
                    color = 'blue',
                    alpha = 0.2,
                )

                self.assertEqual(len(view.axes.patches), 1)
                self.assertEqual(len(view.axes.texts), 1)
                patch = view.axes.patches[0]
                text = view.axes.texts[0]
                self.assertIsInstance(patch, Rectangle)
                self.assertAlmostEqual(patch.get_x(), 10.0)
                self.assertAlmostEqual(patch.get_width(), 10.0)
                self.assertEqual(text.get_position(), (10.0, 25.0))
                self.assertEqual(text.get_text(), 'Event 1')

                # Update existing span with new bounds.
                view.axes.set_ylim(-5.0, 50.0)
                view.plot_annotation_vspan(
                    15.0, 35.0,
                    parent_rid = '/plugin/show_events',
                    key = 'ev1',
                    label = 'Event 1',
                )

                self.assertEqual(len(view.axes.patches), 1)
                self.assertEqual(len(view.axes.texts), 1)
                self.assertAlmostEqual(patch.get_x(), 15.0)
                self.assertAlmostEqual(patch.get_width(), 20.0)
                self.assertEqual(text.get_position(), (15.0, 50.0))

                # Clear span cleanly.
                view.clear_annotation_artist(mode = 'vspan',
                                             parent_rid = '/plugin/show_events')
                self.assertEqual(len(view.axes.patches), 0)
                self.assertEqual(len(view.axes.texts), 0)
                self.assertEqual(len(view.annotation_artists), 0)

    def test_vspan_create_update_clear_with_utcdatetime_and_int_label(self):
        t0 = UTCDateTime('2023-06-15T12:00:00')
        t1 = t0 + 12.5
        t2 = t0 + 5.0
        t3 = t0 + 25.0

        for view_cls in self.VIEW_CLASSES:
            with self.subTest(view = view_cls.__name__):
                view = _make_dummy_view(view_cls)

                view.plot_annotation_vspan(
                    t0, t1,
                    parent_rid = '/plugin/show_events',
                    key = 42,
                    label = 42,
                    color = 'green',
                )

                self.assertEqual(len(view.axes.patches), 1)
                self.assertEqual(len(view.axes.texts), 1)
                patch = view.axes.patches[0]
                text = view.axes.texts[0]
                self.assertEqual(patch.get_x(), t0)
                self.assertAlmostEqual(float(patch.get_width()), 12.5)
                self.assertEqual(text.get_text(), '42')

                view.plot_annotation_vspan(
                    t2, t3,
                    parent_rid = '/plugin/show_events',
                    key = 42,
                    label = 42,
                )

                self.assertEqual(patch.get_x(), t2)
                self.assertAlmostEqual(float(patch.get_width()), 20.0)
                self.assertEqual(text.get_position(), (t2, 25.0))

                view.clear_annotation_artist(mode = 'vspan',
                                             parent_rid = '/plugin/show_events')
                self.assertEqual(len(view.axes.patches), 0)
                self.assertEqual(len(view.axes.texts), 0)

    def test_vspan_with_empty_string_label(self):
        for view_cls in self.VIEW_CLASSES:
            with self.subTest(view = view_cls.__name__):
                view = _make_dummy_view(view_cls)

                view.plot_annotation_vspan(
                    1.0, 4.0,
                    parent_rid = '/plugin/detections',
                    key = 'det1',
                    label = '',
                )

                self.assertEqual(len(view.axes.patches), 1)
                self.assertEqual(len(view.axes.texts), 1)
                self.assertEqual(view.axes.texts[0].get_text(), '')

                view.plot_annotation_vspan(
                    2.0, 6.0,
                    parent_rid = '/plugin/detections',
                    key = 'det1',
                    label = '',
                )
                self.assertAlmostEqual(view.axes.patches[0].get_x(), 2.0)
                self.assertAlmostEqual(view.axes.patches[0].get_width(), 4.0)

                view.clear_annotation_artist(mode = 'vspan')
                self.assertEqual(len(view.axes.patches), 0)
                self.assertEqual(len(view.axes.texts), 0)

    def test_vspan_without_label_and_with_label_none(self):
        for view_cls in self.VIEW_CLASSES:
            for extra_kwargs in ({}, {'label': None}):
                with self.subTest(view = view_cls.__name__, kwargs = extra_kwargs):
                    view = _make_dummy_view(view_cls)

                    # Creation must not fail with RuntimeError('Unknown artist type.').
                    view.plot_annotation_vspan(
                        10.0, 20.0,
                        parent_rid = '/plugin/unlabeled',
                        key = 'k1',
                        **extra_kwargs
                    )

                    self.assertEqual(len(view.axes.patches), 1)
                    self.assertEqual(len(view.axes.texts), 0)

                    # Update must not fail with IndexError on empty text_artist list.
                    view.plot_annotation_vspan(
                        12.0, 28.0,
                        parent_rid = '/plugin/unlabeled',
                        key = 'k1',
                        **extra_kwargs
                    )

                    patch = view.axes.patches[0]
                    self.assertAlmostEqual(patch.get_x(), 12.0)
                    self.assertAlmostEqual(patch.get_width(), 16.0)
                    self.assertEqual(len(view.axes.texts), 0)

                    view.clear_annotation_artist(mode = 'vspan')
                    self.assertEqual(len(view.axes.patches), 0)
                    self.assertEqual(len(view.annotation_artists), 0)

    def test_vspan_polygon_fallback_for_matplotlib_pre_3_8(self):
        for view_cls in self.VIEW_CLASSES:
            with self.subTest(view = view_cls.__name__):
                view = _make_dummy_view(view_cls)
                poly = Polygon([[0, 0], [0, 1], [5, 1], [5, 0], [0, 0]])
                view.axes.add_patch(poly)

                ann = AnnotationArtist(mode = 'vspan',
                                       parent_rid = '/plugin/legacy',
                                       key = 'poly1')
                ann.add_artist([poly, ])
                view.annotation_artists.append(ann)

                view.plot_annotation_vspan(
                    3.0, 9.0,
                    parent_rid = '/plugin/legacy',
                    key = 'poly1',
                )

                expected = np.array([[3.0, 0.0],
                                     [3.0, 1.0],
                                     [9.0, 1.0],
                                     [9.0, 0.0],
                                     [3.0, 0.0]])
                np.testing.assert_allclose(poly.get_xy(), expected)

                view.clear_annotation_artist(mode = 'vspan')
                self.assertEqual(len(view.axes.patches), 0)


class TestPlotAnnotationVline(unittest.TestCase):
    '''Verify plot_annotation_vline across DemoView, ArrayDemoView, and DetectStaLtaView.'''

    VIEW_CLASSES = (DemoView, ArrayDemoView, DetectStaLtaView)

    def test_vline_create_update_clear_with_label(self):
        for view_cls in self.VIEW_CLASSES:
            with self.subTest(view = view_cls.__name__):
                view = _make_dummy_view(view_cls)

                view.plot_annotation_vline(
                    10.0,
                    parent_rid = '/plugin/picks',
                    key = 'p1',
                    label = 'P',
                )

                self.assertEqual(len(view.axes.lines), 1)
                self.assertEqual(len(view.axes.texts), 1)

                # Update with scalar x must work (no RuntimeError: x must be a sequence).
                view.plot_annotation_vline(
                    22.5,
                    parent_rid = '/plugin/picks',
                    key = 'p1',
                    label = 'P',
                )

                self.assertEqual(len(view.axes.lines), 1)
                self.assertEqual(len(view.axes.texts), 1)
                np.testing.assert_allclose(view.axes.lines[0].get_xdata(), [22.5, 22.5])
                self.assertAlmostEqual(view.axes.texts[0].get_position()[0], 22.5)

                view.clear_annotation_artist(mode = 'vline')
                self.assertEqual(len(view.axes.lines), 0)
                self.assertEqual(len(view.axes.texts), 0)
                self.assertEqual(len(view.annotation_artists), 0)

    def test_vline_without_label_and_with_label_none(self):
        for view_cls in self.VIEW_CLASSES:
            for extra_kwargs in ({}, {'label': None}):
                with self.subTest(view = view_cls.__name__, kwargs = extra_kwargs):
                    view = _make_dummy_view(view_cls)

                    view.plot_annotation_vline(
                        10.0,
                        parent_rid = '/plugin/picks',
                        key = 'p2',
                        **extra_kwargs
                    )

                    self.assertEqual(len(view.axes.lines), 1)
                    self.assertEqual(len(view.axes.texts), 0)

                    view.plot_annotation_vline(
                        18.0,
                        parent_rid = '/plugin/picks',
                        key = 'p2',
                        **extra_kwargs
                    )

                    np.testing.assert_allclose(view.axes.lines[0].get_xdata(), [18.0, 18.0])
                    self.assertEqual(len(view.axes.texts), 0)

                    view.clear_annotation_artist(mode = 'vline')
                    self.assertEqual(len(view.axes.lines), 0)
                    self.assertEqual(len(view.annotation_artists), 0)


class TestNoDeprecatedArtistListRemoveCalls(unittest.TestCase):
    '''Ensure no deprecated axes.<ArtistList>.remove() calls remain in psysmon.'''

    DEPRECATED_PATTERN = re.compile(
        r'\.(patches|texts|lines|collections|images|artists)\.remove\('
    )

    def test_zero_deprecated_artist_list_remove_calls_in_psysmon(self):
        psysmon_root = os.path.abspath(
            os.path.join(os.path.dirname(__file__), '..', '..', '..')
        )
        matches = []
        for dirpath, _dirnames, filenames in os.walk(psysmon_root):
            for fname in filenames:
                if not fname.endswith('.py'):
                    continue
                fpath = os.path.join(dirpath, fname)
                if os.path.abspath(fpath) == os.path.abspath(__file__):
                    continue
                with open(fpath, 'r', encoding = 'utf-8', errors = 'replace') as fh:
                    for lineno, line in enumerate(fh, start = 1):
                        stripped = line.lstrip()
                        if stripped.startswith('#'):
                            continue
                        if self.DEPRECATED_PATTERN.search(line):
                            rel = os.path.relpath(fpath, psysmon_root)
                            matches.append('{}:{}: {}'.format(rel, lineno, line.strip()))

        self.assertEqual(
            matches,
            [],
            'Found deprecated Matplotlib ArtistList.remove() calls:\n' + '\n'.join(matches),
        )


if __name__ == '__main__':
    unittest.main()
