import hashlib
import pathlib
import yaml
from typing import Dict, Any

def compute_file_hash(file_path: str) -> str:
    """Compute SHA256 hash of a file"""
    sha256 = hashlib.sha256()
    path = pathlib.Path(file_path)

    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            sha256.update(chunk)

    return sha256.hexdigest()

def compute_config_hash(config_dict: Dict[str, Any]) -> str:
    """Compute SHA256 hash of configuration (canonical YAML)"""
    # Convert to canonical YAML string for consistent hashing
    canonical_yaml = yaml.dump(config_dict, sort_keys=True, default_flow_style=False)
    sha256 = hashlib.sha256(canonical_yaml.encode('utf-8'))
    return sha256.hexdigest()

def get_model_info(model_path: str, compute_type: str, device: str) -> Dict[str, str]:
    """Get model information for reproducibility"""
    return {
        'model_path': model_path,
        'compute_type': compute_type,
        'device': device,
        'model_hash': compute_file_hash(model_path) if pathlib.Path(model_path).exists() else 'N/A'
    }
