from agents.adapters.ashby import AshbyAdapter
from agents.adapters.base import Adapter, AdapterError
from agents.adapters.greenhouse import GreenhouseAdapter
from agents.adapters.lever import LeverAdapter
from agents.adapters.remoteok import RemoteOkAdapter

ADAPTERS: dict[str, Adapter] = {
    "greenhouse": GreenhouseAdapter(),
    "lever": LeverAdapter(),
    "ashby": AshbyAdapter(),
    "remoteok": RemoteOkAdapter(),
}

__all__ = ["ADAPTERS", "Adapter", "AdapterError"]
