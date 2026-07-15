import os
from setuptools import setup, find_packages

with open(os.path.join(os.path.dirname(__file__), "README.md"), encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="assets-email-connector",
    version="0.1.0",
    description="Enterprise Email Connector for Assets",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="Enterprise Development Team",
    url="https://github.com/TYN-NIFO/assets-email-connector",
    license="Apache-2.0",
    packages=find_packages(),
    install_requires=["msal>=1.20.0"],
    python_requires=">=3.8",
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
)
