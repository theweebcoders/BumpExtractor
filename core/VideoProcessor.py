"""
Video processing module for bump extraction.

Handles:
- Video file validation
- Frame extraction for preview
- Bump extraction using FFmpeg
- Video metadata retrieval
"""

import subprocess
import os
import json
from pathlib import Path
from typing import Optional, Dict, Tuple
import cv2
import numpy as np
from PIL import Image


class VideoProcessor:
    """Handles video file operations using FFmpeg and OpenCV."""

    def __init__(self):
        """Initialize video processor."""
        self.ffmpeg_path = self._find_ffmpeg()
        self.ffprobe_path = self._find_ffprobe()

    def _find_ffmpeg(self) -> str:
        """
        Locate FFmpeg executable.

        Returns:
            Path to ffmpeg executable

        Raises:
            RuntimeError: If FFmpeg not found
        """
        # Try common locations
        candidates = ['ffmpeg', 'ffmpeg.exe', '/usr/local/bin/ffmpeg', '/usr/bin/ffmpeg']

        for candidate in candidates:
            try:
                result = subprocess.run(
                    [candidate, '-version'],
                    capture_output=True,
                    timeout=5
                )
                if result.returncode == 0:
                    return candidate
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue

        raise RuntimeError(
            "FFmpeg not found. Please install FFmpeg and ensure it's in your system PATH.\n"
            "Download from: https://ffmpeg.org/download.html"
        )

    def _find_ffprobe(self) -> str:
        """
        Locate FFprobe executable.

        Returns:
            Path to ffprobe executable

        Raises:
            RuntimeError: If FFprobe not found
        """
        # Try common locations
        candidates = ['ffprobe', 'ffprobe.exe', '/usr/local/bin/ffprobe', '/usr/bin/ffprobe']

        for candidate in candidates:
            try:
                result = subprocess.run(
                    [candidate, '-version'],
                    capture_output=True,
                    timeout=5
                )
                if result.returncode == 0:
                    return candidate
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue

        raise RuntimeError(
            "FFprobe not found. Please install FFmpeg (includes FFprobe) and ensure it's in your system PATH.\n"
            "Download from: https://ffmpeg.org/download.html"
        )

    def get_video_info(self, video_path: str) -> Dict:
        """
        Get video metadata using ffprobe.

        Args:
            video_path: Path to video file

        Returns:
            Dictionary containing:
                - duration: Video duration in seconds
                - width: Video width in pixels
                - height: Video height in pixels
                - fps: Frames per second
                - codec: Video codec name
                - bitrate: Bitrate in bits/second

        Raises:
            FileNotFoundError: If video file doesn't exist
            RuntimeError: If ffprobe fails to read video
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")

        cmd = [
            self.ffprobe_path,
            '-v', 'quiet',
            '-print_format', 'json',
            '-show_format',
            '-show_streams',
            video_path
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)

            if result.returncode != 0:
                raise RuntimeError(f"FFprobe failed: {result.stderr}")

            data = json.loads(result.stdout)

            # Find video stream
            video_stream = None
            for stream in data.get('streams', []):
                if stream.get('codec_type') == 'video':
                    video_stream = stream
                    break

            if not video_stream:
                raise RuntimeError("No video stream found in file")

            format_data = data.get('format', {})

            return {
                'duration': float(format_data.get('duration', 0)),
                'width': int(video_stream.get('width', 0)),
                'height': int(video_stream.get('height', 0)),
                'fps': eval(video_stream.get('r_frame_rate', '0/1')),  # Fraction like "30000/1001"
                'codec': video_stream.get('codec_name', 'unknown'),
                'bitrate': int(format_data.get('bit_rate', 0))
            }

        except subprocess.TimeoutExpired:
            raise RuntimeError("FFprobe timeout - file may be corrupted or too large")
        except json.JSONDecodeError:
            raise RuntimeError("Failed to parse FFprobe output")
        except Exception as e:
            raise RuntimeError(f"Error reading video metadata: {str(e)}")

    def extract_bump(
        self,
        video_path: str,
        start_time: float,
        end_time: float,
        output_path: str,
        copy_codec: bool = True
    ) -> bool:
        """
        Extract video segment using FFmpeg.

        Args:
            video_path: Source video file path
            start_time: Start time in seconds
            end_time: End time in seconds
            output_path: Output file path for extracted bump
            copy_codec: If True, copy codec (fast). If False, re-encode (slower but more compatible)

        Returns:
            True if extraction successful

        Raises:
            FileNotFoundError: If video file doesn't exist
            RuntimeError: If FFmpeg extraction fails
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")

        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        # Calculate duration
        duration = end_time - start_time

        if duration <= 0:
            raise ValueError("End time must be greater than start time")

        # Build FFmpeg command
        cmd = [
            self.ffmpeg_path,
            '-ss', str(start_time),  # Seek to start time
            '-i', video_path,         # Input file
            '-t', str(duration),      # Duration to extract
        ]

        if copy_codec:
            # Fast extraction - copy streams without re-encoding
            cmd.extend([
                '-c', 'copy',         # Copy all streams
                '-avoid_negative_ts', 'make_zero'  # Fix timestamp issues
            ])
        else:
            # Re-encode (slower but more compatible)
            cmd.extend([
                '-c:v', 'libx264',    # H.264 video codec
                '-preset', 'medium',   # Encoding speed/quality tradeoff
                '-crf', '23',          # Quality (lower = better, 23 is good default)
                '-c:a', 'aac',         # AAC audio codec
                '-b:a', '192k'         # Audio bitrate
            ])

        cmd.extend([
            '-y',                      # Overwrite output file
            output_path
        ])

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )

            if result.returncode != 0:
                # If copy mode failed, try re-encoding
                if copy_codec:
                    return self.extract_bump(
                        video_path,
                        start_time,
                        end_time,
                        output_path,
                        copy_codec=False
                    )
                else:
                    raise RuntimeError(f"FFmpeg extraction failed: {result.stderr}")

            # Verify output file was created
            if not os.path.exists(output_path):
                raise RuntimeError("Output file was not created")

            if os.path.getsize(output_path) == 0:
                raise RuntimeError("Output file is empty")

            return True

        except subprocess.TimeoutExpired:
            raise RuntimeError("FFmpeg extraction timeout - duration too long or system overloaded")
        except Exception as e:
            raise RuntimeError(f"Error during extraction: {str(e)}")

    def get_frame_at_time(self, video_path: str, time_seconds: float, width: int = 640) -> Optional[Image.Image]:
        """
        Extract a single frame at specified time for preview.

        Args:
            video_path: Path to video file
            time_seconds: Time in seconds to extract frame
            width: Desired width for preview (maintains aspect ratio)

        Returns:
            PIL Image of frame, or None if extraction fails
        """
        if not os.path.exists(video_path):
            return None

        try:
            cap = cv2.VideoCapture(video_path)

            if not cap.isOpened():
                return None

            # Seek to time
            cap.set(cv2.CAP_PROP_POS_MSEC, time_seconds * 1000)

            ret, frame = cap.read()
            cap.release()

            if not ret:
                return None

            # Convert BGR to RGB
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Convert to PIL Image
            img = Image.fromarray(frame_rgb)

            # Resize maintaining aspect ratio
            aspect_ratio = img.height / img.width
            new_height = int(width * aspect_ratio)
            img = img.resize((width, new_height), Image.Resampling.LANCZOS)

            return img

        except Exception:
            return None

    def validate_video_file(self, video_path: str) -> Tuple[bool, Optional[str]]:
        """
        Validate that file is a valid video file.

        Args:
            video_path: Path to video file

        Returns:
            Tuple of (is_valid, error_message)
        """
        if not os.path.exists(video_path):
            return False, "File does not exist"

        if not os.path.isfile(video_path):
            return False, "Path is not a file"

        # Check file extension
        valid_extensions = ['.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', '.m4v', '.webm']
        ext = os.path.splitext(video_path)[1].lower()

        if ext not in valid_extensions:
            return False, f"Unsupported file extension: {ext}"

        # Try to read metadata
        try:
            info = self.get_video_info(video_path)

            if info['duration'] <= 0:
                return False, "Video has no duration (may be corrupted)"

            if info['width'] <= 0 or info['height'] <= 0:
                return False, "Invalid video dimensions"

            return True, None

        except Exception as e:
            return False, f"Cannot read video: {str(e)}"

    def format_time(self, seconds: float) -> str:
        """
        Format time in seconds to HH:MM:SS.mmm format.

        Args:
            seconds: Time in seconds

        Returns:
            Formatted time string
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = seconds % 60

        return f"{hours:02d}:{minutes:02d}:{secs:06.3f}"

    def parse_time(self, time_str: str) -> float:
        """
        Parse time string in HH:MM:SS.mmm format to seconds.

        Args:
            time_str: Time string

        Returns:
            Time in seconds

        Raises:
            ValueError: If time string is invalid format
        """
        try:
            parts = time_str.split(':')

            if len(parts) != 3:
                raise ValueError("Time must be in HH:MM:SS.mmm format")

            hours = int(parts[0])
            minutes = int(parts[1])
            seconds = float(parts[2])

            total = hours * 3600 + minutes * 60 + seconds

            if total < 0:
                raise ValueError("Time cannot be negative")

            return total

        except (ValueError, IndexError) as e:
            raise ValueError(f"Invalid time format: {str(e)}")
