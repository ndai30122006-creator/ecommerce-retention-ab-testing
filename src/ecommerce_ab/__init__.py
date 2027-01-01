"""ShopVN E-Commerce Retention & A/B Testing Analytics package."""

from ecommerce_ab.config import ProjectConfig
from ecommerce_ab.io import DataStore

__version__ = "0.2.0"

__all__ = ["DataStore", "ProjectConfig", "__version__"]
