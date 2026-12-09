"""Poses: `origin` is `xyz` and `rpy`, rotations about the fixed x, y, z axes (CMP-2); composed for an attachment
`from` a frame and for a root (ASM-4, CMP-13), and written back as `xyz` and `rpy`."""
import math

import pytest

from rodl.description.poses import Transform


def close(a, b, tol=1e-12):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def test_identity_leaves_a_point_unchanged():
    assert Transform.identity().apply((1.0, 2.0, 3.0)) == (1.0, 2.0, 3.0)


def test_a_pose_rotates_by_yaw_then_translates():
    t = Transform.from_pose((1.0, 0.0, 0.0), (0.0, 0.0, math.pi / 2))
    assert close(t.apply((1.0, 0.0, 0.0)), (1.0, 1.0, 0.0))


def test_roll_pitch_yaw_are_about_the_fixed_axes():
    """URDF: R = Rz(yaw) · Ry(pitch) · Rx(roll)."""
    r, p, y = 0.3, -0.7, 1.1
    combined = Transform.from_pose((0.0, 0.0, 0.0), (r, p, y))
    steps = (Transform.from_pose((0.0, 0.0, 0.0), (0.0, 0.0, y))
             .compose(Transform.from_pose((0.0, 0.0, 0.0), (0.0, p, 0.0)))
             .compose(Transform.from_pose((0.0, 0.0, 0.0), (r, 0.0, 0.0))))
    assert close(combined.apply((0.2, 0.5, -0.9)), steps.apply((0.2, 0.5, -0.9)))


def test_distance_between_transforms():
    a = Transform.from_pose((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    b = Transform.from_pose((0.0, 3e-9, 4e-9), (0.0, 0.0, 2e-9))
    translation, rotation = a.distance(b)
    assert translation == pytest.approx(5e-9)
    assert rotation == pytest.approx(2e-9, rel=1e-6)


def test_a_rotation_about_an_axis():
    t = Transform.about((0.0, 0.0, 1.0), math.pi / 2)
    assert close(t.apply((1.0, 0.0, 0.0)), (0.0, 1.0, 0.0))


def test_the_inverse_undoes_a_transform():
    t = Transform.from_pose((0.1, -0.2, 0.3), (0.4, -0.5, 0.6))
    assert close(t.inverse().compose(t).apply((0.7, 0.8, 0.9)), (0.7, 0.8, 0.9))
    assert close(t.compose(t.inverse()).apply((0.7, 0.8, 0.9)), (0.7, 0.8, 0.9))


@pytest.mark.parametrize("xyz, rpy", [
    ((0.1, -0.2, 0.3), (0.4, -0.5, 0.6)),
    ((0.0, 0.0, 0.0), (-math.pi / 2, 0.0, -math.pi / 2)),
    ((1.0, 2.0, 3.0), (0.0, 0.0, 0.0)),
])
def test_a_transform_written_back_as_xyz_rpy(xyz, rpy):
    t = Transform.from_pose(xyz, rpy)
    back = Transform.from_pose(*t.xyz_rpy())
    assert t.distance(back) == pytest.approx((0.0, 0.0), abs=1e-12)
    assert close(t.xyz_rpy()[0], xyz)


@pytest.mark.parametrize("pitch", [math.pi / 2, -math.pi / 2])
def test_a_pitch_of_a_quarter_turn_is_written_back(pitch):
    """Gimbal lock: roll and yaw are one rotation; the pose is the same."""
    t = Transform.from_pose((0.0, 0.0, 0.0), (0.3, pitch, 0.2))
    back = Transform.from_pose(*t.xyz_rpy())
    assert t.distance(back) == pytest.approx((0.0, 0.0), abs=1e-9)
