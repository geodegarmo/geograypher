from pathlib import Path

import pytest

from geograypher.cameras.derived_cameras import MetashapeCameraSet
from geograypher.utils.parsing import parse_common_image_folder

# Minimal camera file with the cameras left to be filled in
CAMERA_FILE_TEMPLATE = """<document version="2.0.0">
  <chunk label="Chunk 1" enabled="true">
    <sensors next_id="1">
      <sensor id="0" type="frame">
        <resolution width="100" height="80"/>
        <calibration type="frame" class="adjusted">
          <resolution width="100" height="80"/>
          <f>100</f>
        </calibration>
      </sensor>
    </sensors>
    <components next_id="1" active_id="0">
      <component id="0" label="Component 1"/>
    </components>
    <cameras>{cameras}</cameras>
  </chunk>
</document>
"""
IDENTITY = "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"


def write_camera_file(folder, labels, unaligned_labels=()):
    """Write a camera file, with all cameras in a group, and return the path to it"""
    aligned = "".join(
        f'<camera sensor_id="0" component_id="0" label="{label}">'
        f"<transform>{IDENTITY}</transform></camera>"
        for label in labels
    )
    unaligned = "".join(
        f'<camera sensor_id="0" label="{label}"/>' for label in unaligned_labels
    )
    camera_file = Path(folder, "cameras.xml")
    camera_file.write_text(
        CAMERA_FILE_TEMPLATE.format(cameras=f"<group>{aligned}{unaligned}</group>")
    )
    return camera_file


class TestParseCommonImageFolder:
    @pytest.mark.parametrize(
        "labels,expected",
        [
            # A single image should give the folder, not the image
            (["/data/a/1.jpg"], "/data/a"),
            # Folders which share leading characters but are different
            (["/data/f1/1.jpg", "/data/f12/1.jpg"], "/data"),
            (["/a/1.jpg", "/b/1.jpg"], "/"),
            # Windows drives and network locations
            (["C:/data/a/1.jpg", "C:/data/b/1.jpg"], "C:\\data"),
            (["//host/share/a/1.jpg", "//host/share/b/1.jpg"], "\\\\host\\share\\"),
        ],
    )
    def test_common_folder(self, tmp_path, labels, expected):
        assert (
            parse_common_image_folder(write_camera_file(tmp_path, labels)) == expected
        )

    def test_includes_unaligned_cameras(self, tmp_path):
        camera_file = write_camera_file(tmp_path, ["/data/a/1.jpg"], ["/data/b/1.jpg"])
        assert parse_common_image_folder(camera_file) == "/data"

    @pytest.mark.parametrize(
        "labels",
        [
            [],
            ["a/1.jpg", "b/1.jpg"],
            ["/data/1.jpg", "2.jpg"],
            ["C:/1.jpg", "D:/1.jpg"],
        ],
    )
    def test_invalid_labels(self, tmp_path, labels):
        with pytest.raises(ValueError):
            parse_common_image_folder(write_camera_file(tmp_path, labels))


class TestDefaultOriginalImageFolder:
    @pytest.mark.parametrize(
        "labels",
        [
            ["/data/nadir/1.jpg", "/data/oblique/1.jpg"],
            ["C:/data/nadir/1.jpg", "C:/data/oblique/1.jpg"],
            # Relative labels should be used unchanged
            ["nadir/1.jpg", "oblique/1.jpg"],
        ],
    )
    def test_default(self, tmp_path, labels):
        camera_set = MetashapeCameraSet(write_camera_file(tmp_path, labels), "/new")
        assert camera_set.get_image_filename(None, absolute=True) == [
            Path("/new/nadir/1.jpg"),
            Path("/new/oblique/1.jpg"),
        ]
        assert camera_set.get_image_filename(None, absolute=False) == [
            Path("nadir/1.jpg"),
            Path("oblique/1.jpg"),
        ]

    def test_provided_value_is_used(self, tmp_path):
        camera_file = write_camera_file(tmp_path, ["/data/a/1.jpg", "/data/a/2.jpg"])
        camera_set = MetashapeCameraSet(
            camera_file, "/new", original_image_folder="/data"
        )
        assert camera_set.get_image_filename(0) == Path("/new/a/1.jpg")

    def test_images_not_moved(self, tmp_path):
        """The subfolder shared by all images should be kept if it is within image_folder"""
        camera_file = write_camera_file(tmp_path, ["/data/nadir/1.jpg"])
        camera_set = MetashapeCameraSet(camera_file, "/data")
        assert camera_set.get_image_filename(0) == Path("/data/nadir/1.jpg")
        assert camera_set.get_image_filename(0, absolute=False) == Path("nadir/1.jpg")
