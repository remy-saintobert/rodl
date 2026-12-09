"""Poses: a rotation matrix and a translation (CMP-2, ASM-4, CMP-13)."""
from __future__ import annotations

import dataclasses
import math

Vector3 = tuple[float, float, float]
Matrix3 = tuple[Vector3, Vector3, Vector3]


@dataclasses.dataclass(frozen=True)
class Transform:
    rotation: Matrix3
    translation: Vector3

    @classmethod
    def identity(cls) -> Transform:
        return cls(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), (0.0, 0.0, 0.0))

    @classmethod
    def from_pose(cls, xyz: Vector3, rpy: Vector3) -> Transform:
        """URDF origin: rotation Rz(yaw) · Ry(pitch) · Rx(roll), then translation."""
        r, p, y = rpy
        cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
        return cls(((cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr),
                    (sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr),
                    (-sp, cp * sr, cp * cr)), tuple(float(v) for v in xyz))

    @classmethod
    def about(cls, axis: Vector3, angle: float) -> Transform:
        """Rotation by `angle` about the unit vector `axis` (Rodrigues)."""
        x, y, z = axis
        c, s = math.cos(angle), math.sin(angle)
        t = 1 - c
        return cls(((t * x * x + c, t * x * y - s * z, t * x * z + s * y),
                    (t * x * y + s * z, t * y * y + c, t * y * z - s * x),
                    (t * x * z - s * y, t * y * z + s * x, t * z * z + c)), (0.0, 0.0, 0.0))

    def compose(self, other: Transform) -> Transform:
        """`self` then `other` in the frame of `self`: self · other."""
        rows = tuple(tuple(sum(self.rotation[i][k] * other.rotation[k][j] for k in range(3)) for j in range(3))
                     for i in range(3))
        return Transform(rows, self.apply(other.translation))

    def apply(self, point: Vector3) -> Vector3:
        return tuple(sum(self.rotation[i][k] * point[k] for k in range(3)) + self.translation[i] for i in range(3))

    def inverse(self) -> Transform:
        r = tuple(tuple(self.rotation[j][i] for j in range(3)) for i in range(3))
        return Transform(r, tuple(-sum(r[i][k] * self.translation[k] for k in range(3)) for i in range(3)))

    def xyz_rpy(self) -> tuple[Vector3, Vector3]:
        """The `xyz` and `rpy` of this transform; at a pitch of a quarter turn, roll is 0."""
        m = self.rotation
        p = math.asin(max(-1.0, min(1.0, -m[2][0])))
        if abs(m[2][0]) > 1 - 1e-12:
            r, y = 0.0, math.atan2(-m[0][1], m[1][1])
        else:
            r, y = math.atan2(m[2][1], m[2][2]), math.atan2(m[1][0], m[0][0])
        return self.translation, (r, p, y)

    def distance(self, other: Transform) -> tuple[float, float]:
        """Distance between the origins (m) and angle of the relative rotation (rad)."""
        translation = math.dist(self.translation, other.translation)
        frobenius = math.sqrt(sum((a - b) ** 2 for ra, rb in zip(self.rotation, other.rotation)
                                  for a, b in zip(ra, rb)))
        return translation, 2 * math.asin(min(1.0, frobenius / (2 * math.sqrt(2))))
