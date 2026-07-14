from setuptools import setup, find_packages

setup(
    name="tcs_email_connector",
    version="0.1.0",
    description="Enterprise Email Connector for Assets",
    author="Enterprise Development Team",
    packages=find_packages(),
    install_requires=["msal>=1.20.0"],
    python_requires=">=3.8",
)
