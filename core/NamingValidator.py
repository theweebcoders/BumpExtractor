"""
Naming validation module for bump file naming conventions.

Implements the complex bump naming rules:
- Generic bumps (no shows)
- Single show bumps
- Transitional bumps (two shows)
- Triple bumps (three shows)

Based on the naming guide provided by the user.
"""

from typing import Optional, Dict, List, Tuple
from enum import Enum
import re


class BumpType(Enum):
    """Bump type categories."""
    GENERIC = "generic"
    SINGLE = "single"
    DOUBLE = "double"
    TRIPLE = "triple"


class Placement(Enum):
    """Single show placement options."""
    BACK = "back"
    TO_ADS = "to ads"
    GENERIC = "generic"
    INTRO = "intro"
    NEXT = "next"


class Transition(Enum):
    """Double show transition options."""
    NEXT_FROM = "Next From"
    FROM = "From"


class NamingValidator:
    """
    Validates and generates bump filenames according to naming conventions.

    Patterns:
    - Generic: [Network] [Version] [Special] [AD_Version]
    - Single: [Network] [Version] [Show] [Placement] [AD_Version] [Color]
    - Double: [Network] [Version] [Show1] [Transition] [Show2] [AD_Version] [Color]
    - Triple: [Network] [Version] [Now] [Show1] [Next] [Show2] [Later] [Show3] [AD_Version] [Color]
    """

    # Valid toonami versions
    VALID_VERSIONS = ["1 0", "2 0", "3 0", "7 0"]

    # Valid colors (optional)
    VALID_COLORS = ["red", "blue", "green", "purple", "yellow", "orange", "pink", "black", "white"]

    def __init__(self):
        """Initialize naming validator."""
        pass

    @staticmethod
    def generate_filename(
        bump_type: BumpType,
        network: str,
        version: str = "2 0",
        show1: Optional[str] = None,
        show2: Optional[str] = None,
        show3: Optional[str] = None,
        placement: Optional[str] = None,
        transition: Optional[str] = None,
        special_name: Optional[str] = None,
        ad_version: Optional[str] = None,
        color: Optional[str] = None
    ) -> str:
        """
        Generate bump filename based on type and parameters.

        Args:
            bump_type: Type of bump (generic, single, double, triple)
            network: Network name (e.g., "Toonami", "Networkless")
            version: Toonami version (e.g., "2 0", "3 0")
            show1: First show name
            show2: Second show name (for double/triple)
            show3: Third show name (for triple)
            placement: Placement type for single show bumps
            transition: Transition type for double bumps
            special_name: Special name for generic bumps
            ad_version: Optional AD version number
            color: Optional color

        Returns:
            Generated filename (without extension)
        """
        parts = []

        # Network and version always first
        parts.append(network)
        parts.append(version)

        if bump_type == BumpType.GENERIC:
            # Generic: [Network] [Version] [Special] [AD_Version]
            if special_name:
                parts.append(special_name)
            if ad_version:
                parts.append(ad_version)

        elif bump_type == BumpType.SINGLE:
            # Single: [Network] [Version] [Show] [Placement] [AD_Version] [Color]
            if show1:
                parts.append(show1)
            if placement:
                parts.append(placement)
            if ad_version:
                parts.append(ad_version)
            if color:
                parts.append(color)

        elif bump_type == BumpType.DOUBLE:
            # Double: [Network] [Version] [Show1] [Transition] [Show2] [AD_Version] [Color]
            if show1:
                parts.append(show1)
            if transition:
                parts.append(transition)
            if show2:
                parts.append(show2)
            if ad_version:
                parts.append(ad_version)
            if color:
                parts.append(color)

        elif bump_type == BumpType.TRIPLE:
            # Triple: [Network] [Version] [Now] [Show1] [Next] [Show2] [Later] [Show3] [AD_Version] [Color]
            parts.append("Now")
            if show1:
                parts.append(show1)
            parts.append("Next")
            if show2:
                parts.append(show2)
            parts.append("Later")
            if show3:
                parts.append(show3)
            if ad_version:
                parts.append(ad_version)
            if color:
                parts.append(color)

        return " ".join(parts)

    @staticmethod
    def validate_filename(filename: str, bump_type: BumpType) -> Tuple[bool, Optional[str]]:
        """
        Validate a bump filename matches expected pattern.

        Args:
            filename: Filename to validate (without extension)
            bump_type: Expected bump type

        Returns:
            Tuple of (is_valid, error_message)
        """
        parts = filename.split()

        if len(parts) < 2:
            return False, "Filename must contain at least Network and Version"

        # Check version is valid
        version = f"{parts[1]} {parts[2]}" if len(parts) > 2 else None
        if version not in NamingValidator.VALID_VERSIONS:
            return False, f"Invalid version '{version}'. Must be one of: {', '.join(NamingValidator.VALID_VERSIONS)}"

        # Type-specific validation
        if bump_type == BumpType.GENERIC:
            if len(parts) < 3:
                return False, "Generic bump must have special name"

        elif bump_type == BumpType.SINGLE:
            if len(parts) < 4:
                return False, "Single show bump must have show name"

        elif bump_type == BumpType.DOUBLE:
            if len(parts) < 6:
                return False, "Double bump must have two shows and transition"
            # Check for transition keywords
            if "Next From" not in filename and "From" not in filename:
                return False, "Double bump must contain 'Next From' or 'From' transition"

        elif bump_type == BumpType.TRIPLE:
            if len(parts) < 8:
                return False, "Triple bump must have three shows with Next/Later keywords"
            if "Next" not in parts or "Later" not in parts:
                return False, "Triple bump must contain 'Next' and 'Later' keywords"

        return True, None

    @staticmethod
    def parse_filename(filename: str) -> Optional[Dict[str, str]]:
        """
        Parse bump filename and extract components.

        Args:
            filename: Filename to parse (without extension)

        Returns:
            Dictionary of parsed components, or None if parsing fails
        """
        parts = filename.split()

        if len(parts) < 2:
            return None

        result = {
            'network': parts[0],
            'version': f"{parts[1]} {parts[2]}" if len(parts) > 2 else None,
            'bump_type': None,
            'shows': [],
            'special_name': None,
            'placement': None,
            'transition': None,
            'ad_version': None,
            'color': None
        }

        # Detect bump type based on keywords
        if "Next" in parts and "Later" in parts:
            result['bump_type'] = BumpType.TRIPLE.value
            # Extract shows around keywords
            # Pattern: ... [Show1] Next [Show2] Later [Show3] ...
            try:
                next_idx = parts.index("Next")
                later_idx = parts.index("Later")

                # Find show positions
                version_end = 3
                if parts[version_end - 1] == "Now":
                    version_end += 1

                result['shows'] = [
                    parts[version_end] if version_end < next_idx else None,
                    parts[next_idx + 1] if next_idx + 1 < later_idx else None,
                    parts[later_idx + 1] if later_idx + 1 < len(parts) else None
                ]
            except (ValueError, IndexError):
                pass

        elif "Next From" in filename:
            result['bump_type'] = BumpType.DOUBLE.value
            result['transition'] = "Next From"
            # Extract shows
            try:
                next_from_text = "Next From"
                idx = filename.index(next_from_text)
                before = filename[:idx].split()
                after = filename[idx + len(next_from_text):].split()

                if len(before) >= 3:
                    result['shows'].append(before[-1])
                if len(after) >= 1:
                    result['shows'].append(after[0])
            except ValueError:
                pass

        elif "From" in parts:
            result['bump_type'] = BumpType.DOUBLE.value
            result['transition'] = "From"
            try:
                from_idx = parts.index("From")
                if from_idx > 3:
                    result['shows'].append(parts[from_idx - 1])
                if from_idx + 1 < len(parts):
                    result['shows'].append(parts[from_idx + 1])
            except ValueError:
                pass

        elif len(parts) >= 4 and parts[3] in [p.value for p in Placement]:
            result['bump_type'] = BumpType.SINGLE.value
            result['shows'] = [parts[3]]
            if len(parts) > 4:
                result['placement'] = parts[4]

        else:
            result['bump_type'] = BumpType.GENERIC.value
            if len(parts) > 3:
                result['special_name'] = parts[3]

        # Extract optional components (AD version and color) from end
        # Work backwards from end of parts list
        if len(parts) > 0:
            last_part = parts[-1]
            if last_part in NamingValidator.VALID_COLORS:
                result['color'] = last_part
                # Check if second-to-last is AD version
                if len(parts) > 1 and parts[-2].isdigit():
                    result['ad_version'] = parts[-2]
            elif last_part.isdigit():
                result['ad_version'] = last_part

        return result

    @staticmethod
    def get_placement_options() -> List[str]:
        """Get list of valid placement options for single show bumps."""
        return [p.value for p in Placement]

    @staticmethod
    def get_transition_options() -> List[str]:
        """Get list of valid transition options for double bumps."""
        return [t.value for t in Transition]

    @staticmethod
    def get_version_options() -> List[str]:
        """Get list of valid Toonami versions."""
        return NamingValidator.VALID_VERSIONS.copy()

    @staticmethod
    def get_color_options() -> List[str]:
        """Get list of valid color options."""
        return NamingValidator.VALID_COLORS.copy()

    @staticmethod
    def sanitize_show_name(show_name: str) -> str:
        """
        Sanitize show name for use in filename.

        Removes special characters, normalizes spacing.

        Args:
            show_name: Raw show name input

        Returns:
            Sanitized show name safe for filename
        """
        # Remove special characters that cause filesystem issues
        sanitized = re.sub(r'[<>:"/\\|?*]', '', show_name)

        # Normalize whitespace
        sanitized = ' '.join(sanitized.split())

        # Trim
        sanitized = sanitized.strip()

        return sanitized
