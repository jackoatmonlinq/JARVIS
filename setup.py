#!/usr/bin/env python
"""Setup script for JARVIS Assistant."""

from setuptools import setup, find_packages

setup(
    name="jarvis-assistant",
    version="0.1.0",
    packages=find_packages(),
    python_requires=">=3.11",
    entry_points={
        "console_scripts": [
            "jarvis=jarvis.main:main",
        ],
    },
)
