"""In-memory OCR data types shared by the engine and report builders."""

from __future__ import annotations

from dataclasses import dataclass

Point = tuple[float, float]


@dataclass(frozen=True, slots=True)
class OcrLine:
    """One recognized text line in the coordinate space of the source image."""

    text: str
    confidence: float
    points: tuple[Point, ...]

    def __post_init__(self) -> None:
        if len(self.points) != 4:
            raise ValueError("an OCR line must have exactly four corner points")

    @property
    def left(self) -> float:
        return min(point[0] for point in self.points)

    @property
    def right(self) -> float:
        return max(point[0] for point in self.points)

    @property
    def top(self) -> float:
        return min(point[1] for point in self.points)

    @property
    def bottom(self) -> float:
        return max(point[1] for point in self.points)

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def center_x(self) -> float:
        return (self.left + self.right) / 2.0

    @property
    def center_y(self) -> float:
        return (self.top + self.bottom) / 2.0


@dataclass(frozen=True, slots=True)
class OcrPage:
    """The complete OCR result for one image."""

    width: int
    height: int
    lines: tuple[OcrLine, ...]
    elapsed_seconds: float = 0.0

    @property
    def is_empty(self) -> bool:
        return not self.lines
