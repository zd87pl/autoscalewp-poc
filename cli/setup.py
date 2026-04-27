from setuptools import setup, find_packages

setup(
    name="autoscalewp-cli",
    version="0.1.0",
    description="AutoscaleWP Developer CLI",
    py_modules=["autoscalewp"],
    entry_points={
        "console_scripts": [
            "autoscalewp=autoscalewp:main",
        ],
    },
    install_requires=[
        "httpx>=0.25.0",
    ],
    python_requires=">=3.10",
)
