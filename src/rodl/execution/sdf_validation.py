"""Optional SDFormat 14 validation of the generated XML (GZ-20 to GZ-22, GZ-24)."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from xml.parsers.expat import ExpatError, ParserCreate

from ..description.nodes import Place
from ..diagnostics import Diagnostic, catalogue


# Sensor::Load also accepts these SDFormat spellings. Sensor::SetType expects the canonical name.
_CAMERA_TYPES = {"depth": "depth_camera", "thermal": "thermal_camera", "wideanglecamera": "wide_angle_camera",
                 "boundingbox": "boundingbox_camera", "rgbd": "rgbd_camera", "segmentation": "segmentation_camera"}


def camera_type(kind: str) -> str:
    return _CAMERA_TYPES.get(kind, kind)


def validate(xml: str, root: ET.Element, places: dict[ET.Element, Place], fallback: Place) -> list[Diagnostic]:
    by_line, invalid_xml = _source_lines(xml, root, places, fallback)
    if invalid_xml is not None:
        return [invalid_xml]
    try:
        import sdformat14 as sdf
    except ImportError:
        return [_diagnostic(catalogue.SDF_NOT_VALIDATED, "SDFormat 14 is unavailable: robot.sdf was not validated",
                            fallback)]

    # Root.Load reports an invalid sensor type without a line. The native setter can identify it.
    sensors = root.findall("model/link/sensor") + root.findall("model/joint/sensor")
    invalid = [_diagnostic(catalogue.SDF_INVALID, f"invalid SDFormat sensor type '{sensor.get('type', '')}'",
                           places.get(sensor, fallback))
               for sensor in sensors if not sdf.Sensor().set_type(camera_type(sensor.get("type", "")))]
    if invalid:
        return invalid

    config = sdf.ParserConfig()
    config.set_unrecognized_elements_policy(sdf.EnforcementPolicy.ERR)
    try:
        sdf.Root().load_sdf_string(xml, config)
    except sdf.SDFErrorsException as failure:
        errors = failure.errors
        causes = [e for e in errors if not _wrapper(e, errors, sdf.ErrorCode)]
        found = []
        for error in causes:
            message = error.message().strip()
            code = catalogue.SDF_INVALID
            if (error.code() == sdf.ErrorCode.ELEMENT_INCORRECT_TYPE
                    and message.startswith("XML Element[") and "not defined in SDF." in message):
                if message.startswith("XML Element[gz_frame_id], child of element[sensor],"):
                    continue
                code = catalogue.SDF_UNRECOGNIZED_ELEMENT
            at = by_line.get(error.line_number(), fallback)
            found.append(_diagnostic(code, message, at))
        return list(dict.fromkeys(found))
    return []


def _wrapper(error, errors, codes) -> bool:
    """Drop the failed string and the enclosing elements when the parser also identifies a failing child."""
    path = error.xml_path()
    if error.code() == codes.STRING_READ or error.message() == "Error reading element <sdf>":
        return any(e.xml_path() for e in errors)
    return (error.code() == codes.ELEMENT_INVALID and path is not None
            and any((e.xml_path() or "").startswith(path + "/") for e in errors))


def _source_lines(xml: str, root: ET.Element, places: dict[ET.Element, Place],
                  fallback: Place) -> tuple[dict[int, Place], Diagnostic | None]:
    inherited = {root: places.get(root, fallback)}
    for parent in root.iter():
        for child in parent:
            inherited[child] = places.get(child, inherited[parent])

    elements = iter(root.iter())
    by_line: dict[int, Place] = {}
    parser = ParserCreate()

    def start(tag: str, attributes: dict[str, str]) -> None:
        by_line[parser.CurrentLineNumber] = inherited[next(elements)]

    parser.StartElementHandler = start
    try:
        parser.Parse(xml, True)
    except ExpatError as error:
        at = by_line.get(error.lineno) or inherited.get(next(elements, None), fallback)
        return by_line, _diagnostic(catalogue.SDF_INVALID_CONTENT, f"invalid XML: {error}", at)
    except UnicodeEncodeError as error:
        return by_line, _diagnostic(catalogue.SDF_INVALID_CONTENT, f"invalid XML text: {error.reason}", fallback)
    return by_line, None


def _diagnostic(code, message: str, at: Place) -> Diagnostic:
    return Diagnostic(code, message, location=at.location(key=False), entries=(at.entry.entry,))
