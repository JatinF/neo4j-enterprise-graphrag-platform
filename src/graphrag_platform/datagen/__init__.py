"""Synthetic data generators. Every dataset records the ground truth it injected,
which becomes the gold standard for the benchmark (no hand labelling needed)."""

from .base import Dataset
from .finance import generate_finance
from .healthcare import generate_healthcare

__all__ = ["Dataset", "generate_finance", "generate_healthcare"]
