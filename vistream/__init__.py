from .core import Gateway, GatewayError
from .client import Client
from .shards import stream_dataset
__version__ = "1.0.0rc1"
__all__ = ["Gateway", "GatewayError", "Client", "stream_dataset"]

