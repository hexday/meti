from setuptools import setup, find_packages

setup(
    name="meti-telegram-bot",
    version="2.2.0",
    description="MeTi - Persian AI Friend for Telegram",
    python_requires=">=3.11,<4.0",
    packages=find_packages(),
    install_requires=[
        "aiogram>=3.15.0,<4.0",
        "sqlalchemy[asyncio]>=2.0.36,<3.0",
        "aiosqlite>=0.20.0,<1.0",
        "httpx>=0.28.0,<1.0",
        "pydantic>=2.10.0,<3.0",
        "pydantic-settings>=2.7.0,<3.0",
        "apscheduler>=3.10.0,<4.0",
        "pyyaml>=6.0,<7.0",
        "python-dotenv>=1.0.0,<2.0",
    ],
)
