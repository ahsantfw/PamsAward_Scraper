"""CSV reading/writing and checkpoint management."""

import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional


def write_awards_csv(awards: List[Dict[str, Any]], output_path: Path, append: bool = False) -> None:
    """
    Write awards data to CSV.
    
    Args:
        awards: List of award dictionaries
        output_path: Path to output CSV file
        append: Whether to append to existing file
    """
    if not awards:
        return
    
    mode = "a" if append else "w"
    file_exists = output_path.exists() and append
    
    fieldnames = [
        "award_number",
        "title",
        "institution",
        "pi",
        "action_type",
        "public_abstract_url",
    ]
    
    with output_path.open(mode, newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        if not file_exists:
            writer.writeheader()
        writer.writerows(awards)


def read_awards_csv(input_path: Path) -> List[Dict[str, str]]:
    """
    Read awards CSV file.
    
    Args:
        input_path: Path to awards CSV
        
    Returns:
        List of award dictionaries
    """
    if not input_path.exists():
        return []
    
    with input_path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_details_csv(details: List[Dict[str, Any]], output_path: Path, append: bool = False) -> None:
    """
    Write award details to CSV.
    
    Args:
        details: List of detail dictionaries
        output_path: Path to output CSV file
        append: Whether to append to existing file
    """
    if not details:
        return
    
    mode = "a" if append else "w"
    file_exists = output_path.exists() and append
    
    fieldnames = [
        "award_number",
        "title",
        "award_status",
        "institution",
        "uei",
        "duns",
        "most_recent_award_date",
        "num_support_periods",
        "pm",
        "current_budget_period",
        "current_project_period",
        "pi",
        "supplement_budget_period",
        "public_abstract",
        "public_abstract_url",
    ]
    
    with output_path.open(mode, newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        if not file_exists:
            writer.writeheader()
        writer.writerows(details)


def save_checkpoint(checkpoint_data: Dict[str, Any], checkpoint_path: Path) -> None:
    """
    Save checkpoint data to JSON file.
    
    Args:
        checkpoint_data: Dictionary with checkpoint information
        checkpoint_path: Path to checkpoint file
    """
    with checkpoint_path.open("w", encoding="utf-8") as f:
        json.dump(checkpoint_data, f, indent=2)


def load_checkpoint(checkpoint_path: Path) -> Optional[Dict[str, Any]]:
    """
    Load checkpoint data from JSON file.
    
    Args:
        checkpoint_path: Path to checkpoint file
        
    Returns:
        Checkpoint data dictionary or None if file doesn't exist
    """
    if not checkpoint_path.exists():
        return None
    
    try:
        with checkpoint_path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return None
