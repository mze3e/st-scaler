from setuptools import setup, find_packages
import os

# Read the contents of README file
this_directory = os.path.abspath(os.path.dirname(__file__))
with open(os.path.join(this_directory, 'README.md'), encoding='utf-8') as f:
    long_description = f.read()

setup(
    name="streamlit-load-balancer",
    version="1.0.0",
    author="Streamlit Load Balancer",
    author_email="info@example.com",
    description="A Streamlit component for automatic user load balancing with configurable server endpoints",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/example/streamlit-load-balancer",
    packages=find_packages(),
    include_package_data=True,
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.7",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
    python_requires=">=3.7",
    install_requires=[
        "streamlit>=1.0.0",
        "toml>=0.10.2; python_version<'3.11'",
    ],
    package_data={
        "streamlit_load_balancer": ["frontend/*"],
    },
)
