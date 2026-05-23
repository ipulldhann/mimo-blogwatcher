from setuptools import setup, find_packages

setup(
    name="mimo-blogwatcher",
    version="0.1.0",
    description="RSS/Blog monitoring with MiMo AI summaries",
    author="ipulldhann",
    python_requires=">=3.10",
    packages=find_packages(),
    install_requires=[
        "feedparser>=6.0.0",
        "aiohttp>=3.9.0",
        "pyyaml>=6.0",
        "openai>=1.0.0",
        "aiofiles>=23.0.0",
        "click>=8.0.0",
    ],
    entry_points={
        "console_scripts": [
            "blogwatcher=blogwatcher.__main__:cli",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
)
