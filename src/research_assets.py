"""Read-only identity and config verification; never loads a checkpoint or uses a GPU.

The checked-in manifest is a trusted local reference, not a digital signature.
Passing verification proves byte identity and declared config compatibility only.
It does not establish dataset rights, training provenance, or model accuracy.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

ROOT = Path(__file__).resolve().parents[1]
NAF_ARCHITECTURE = {
    "name": "nafnet", "width": 32, "enc_blocks": [1, 1, 1, 2],
    "middle_blocks": 2, "dec_blocks": [1, 1, 1, 1],
}
RESTORE_PREPROCESSING = {
    "color": "RGB", "range": [0, 1], "layout": "NCHW",
    "padding": "replicate_multiple_16", "output": "same_size_clamped_0_1",
}
OCR_CNN = {
    "hidden": 256, "pretrained": False,
    "ks": [[2, 2], [2, 2], [2, 1], [2, 1], [1, 1]],
    "ss": [[2, 2], [2, 2], [2, 1], [2, 1], [1, 1]],
}
OCR_TRANSFORMER = {
    "d_model": 256, "nhead": 8, "num_encoder_layers": 6, "num_decoder_layers": 6,
    "dim_feedforward": 2048, "max_seq_length": 1024,
    "pos_dropout": 0.1, "trans_dropout": 0.1,
}
OCR_PREPROCESSING = {
    "color": "RGB", "range": [0, 1], "layout": "NCHW", "image_height": 32,
    "image_min_width": 32, "image_max_width": 768,
    "resize": "PIL_LANCZOS_aspect_ceil_multiple_10_clamp",
    "beamsearch": False, "max_decode_length": 128,
}
SPECIAL_IDS = {"pad": 0, "sos": 1, "eos": 2, "mask": 3}
OCR_VOCAB_SHA256 = "3eb873363bf52a39067ad7b737291ec725f64265fea38d2bd82a5310f668fe11"
OCR_VOCAB_CHARACTERS = 229


class AssetError(ValueError):
    """An intentionally sanitized verification failure code."""


def require(condition, code):
    if not condition:
        raise AssetError(code)


def valid_sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def artifact_path(root, artifact):
    require(isinstance(artifact, dict), "artifact_schema")
    path = artifact.get("path")
    require(isinstance(path, str) and bool(path), "artifact_path")
    require("\\" not in path and ":" not in path and "\x00" not in path, "artifact_path")
    parts = path.split("/")
    require(not PurePosixPath(path).is_absolute()
            and all(part not in ("", ".", "..") for part in parts), "artifact_path")
    target = root.joinpath(*parts).resolve()
    require(target.is_relative_to(root), "artifact_path_escape")
    return target


def verify_artifact(root, artifact):
    path = artifact_path(root, artifact)
    size = artifact.get("size_bytes")
    require(type(size) is int and size >= 0 and valid_sha(artifact.get("sha256")), "artifact_schema")
    require(path.is_file(), "artifact_missing")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    require(path.stat().st_size == size and digest == artifact["sha256"], "artifact_mismatch")
    return path


def read_config(path):
    require(path.stat().st_size <= 1024 * 1024, "config_too_large")
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        config = json.loads(text)
    elif path.suffix.lower() in (".yml", ".yaml"):
        import yaml
        try:
            config = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise AssetError("config_invalid") from exc
    else:
        raise AssetError("config_format")
    require(isinstance(config, dict), "config_schema")
    return config


def verify_config(profile, config):
    architecture = profile.get("architecture")
    preprocessing = profile.get("preprocessing")
    if profile["kind"] == "restoration":
        require(architecture == NAF_ARCHITECTURE, "architecture_contract")
        require(preprocessing == RESTORE_PREPROCESSING, "preprocessing_contract")
        require(config.get("arch") == "nafnet" and config.get("width") in (32, "32")
                and type(config.get("width")) in (str, int), "config_architecture")
        require(profile.get("vocabulary") is None, "vocabulary_contract")
        return
    require(architecture == {"name": "vgg19_bn_transformer", "cnn": OCR_CNN,
                             "transformer": OCR_TRANSFORMER}, "architecture_contract")
    require(preprocessing == OCR_PREPROCESSING, "preprocessing_contract")
    require(config.get("backbone") == "vgg19_bn" and config.get("seq_modeling") == "transformer",
            "config_architecture")
    require(config.get("cnn") == OCR_CNN and config.get("transformer") == OCR_TRANSFORMER,
            "config_architecture")
    dataset = config.get("dataset", {})
    predictor = config.get("predictor", {})
    require(isinstance(dataset, dict) and isinstance(predictor, dict), "config_schema")
    require(all(dataset.get(key) == OCR_PREPROCESSING[key]
                for key in ("image_height", "image_min_width", "image_max_width"))
            and predictor.get("beamsearch") is False, "config_preprocessing")
    vocab = profile.get("vocabulary")
    chars = config.get("vocab")
    require(isinstance(vocab, dict) and isinstance(chars, str) and bool(chars), "vocabulary_schema")
    require(vocab.get("sha256") == OCR_VOCAB_SHA256 and type(vocab.get("characters")) is int
            and vocab["characters"] == len(chars) == OCR_VOCAB_CHARACTERS
            and len(set(chars)) == len(chars)
            and vocab.get("special_ids") == SPECIAL_IDS
            and hashlib.sha256(chars.encode("utf-8")).hexdigest() == vocab["sha256"],
            "vocabulary_mismatch")


def verify_profile(root, profile, profiles):
    require(profile.get("kind") in ("restoration", "recognition"), "profile_kind")
    rights = profile.get("rights")
    require(isinstance(rights, dict) and rights.get("status") == "UNKNOWN"
            and rights.get("usage") == "research_only"
            and isinstance(rights.get("unresolved"), list) and bool(rights["unresolved"])
            and all(isinstance(item, str) and bool(item) for item in rights["unresolved"]),
            "rights_unresolved_required")
    verify_artifact(root, profile.get("checkpoint"))
    config_path = verify_artifact(root, profile.get("config"))
    verify_config(profile, read_config(config_path))
    lineage = profile.get("lineage")
    require(isinstance(lineage, dict) and isinstance(lineage.get("parent"), str)
            and bool(lineage["parent"]) and isinstance(lineage.get("evidence"), list), "lineage_schema")
    for evidence in lineage["evidence"]:
        verify_artifact(root, evidence)
    parent = lineage["parent"]
    if parent != "UNKNOWN":
        require(parent != profile["id"] and valid_sha(lineage.get("parent_checkpoint_sha256")),
                "lineage_parent")
        parents = [item for item in profiles if item.get("id") == parent]
        if parents:
            require(parents[0]["checkpoint"]["sha256"] == lineage["parent_checkpoint_sha256"],
                    "lineage_parent_mismatch")
        else:
            require(lineage.get("parent_status") == "metadata_only" and bool(lineage["evidence"]),
                    "lineage_parent_unverified")
    ancestors = {item.get("id"): item for item in profiles if isinstance(item, dict)}
    visited = set()
    current = profile["id"]
    while current in ancestors:
        require(current not in visited, "lineage_cycle")
        visited.add(current)
        ancestor_lineage = ancestors[current].get("lineage")
        require(isinstance(ancestor_lineage, dict)
                and isinstance(ancestor_lineage.get("parent"), str), "lineage_schema")
        current = ancestor_lineage["parent"]


def failure_report(code):
    return {"ok": False, "checkpoint_deserialized": False, "gpu_verified": False,
            "verified_profiles": [], "errors": [{"scope": "manifest", "code": code}]}


def verify_manifest(manifest, root=ROOT):
    """Return sanitized findings while reading only files contained by root."""
    root = Path(root).resolve()
    report = {"ok": True, "checkpoint_deserialized": False, "gpu_verified": False,
              "rights": "research_only_unresolved", "verified_profiles": [],
              "verified_archived": [], "errors": []}
    if (not isinstance(manifest, dict) or type(manifest.get("schema_version")) is not int
            or manifest["schema_version"] != 1 or not isinstance(manifest.get("profiles"), list)
            or not manifest["profiles"] or not isinstance(manifest.get("archived"), list)):
        return failure_report("manifest_schema")
    seen = set()
    for section in ("profiles", "archived"):
        for index, entry in enumerate(manifest[section]):
            scope = f"{section}[{index}]"
            try:
                require(isinstance(entry, dict), "entry_schema")
                identifier = entry.get("id")
                require(isinstance(identifier, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", identifier)
                        and identifier not in seen, "entry_id")
                seen.add(identifier)
                if section == "profiles":
                    verify_profile(root, entry, manifest["profiles"])
                else:
                    require(entry.get("selected") is False and isinstance(entry.get("reason"), str)
                            and bool(entry["reason"]), "archived_schema")
                    verify_artifact(root, entry.get("checkpoint"))
                    if "config" in entry:
                        verify_artifact(root, entry["config"])
                report[f"verified_{section}"].append(identifier)
            except AssetError as exc:
                report["errors"].append({"scope": scope, "code": str(exc)})
            except (OSError, ValueError, TypeError, KeyError, AttributeError, ImportError):
                report["errors"].append({"scope": scope, "code": "artifact_or_config_invalid"})
    report["ok"] = not report["errors"]
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "configs/research_assets.json")
    parser.add_argument("--root", type=Path, default=ROOT, help="Explicit local artifact containment root")
    parser.add_argument("--verify", action="store_true", help="Verify only (also the default)")
    args = parser.parse_args(argv)
    try:
        require(args.manifest.stat().st_size <= 1024 * 1024, "manifest_too_large")
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        report = verify_manifest(manifest, args.root)
    except AssetError as exc:
        report = failure_report(str(exc))
    except (OSError, ValueError):
        report = failure_report("manifest_unreadable_or_invalid")
    print(json.dumps(report, ensure_ascii=True, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
