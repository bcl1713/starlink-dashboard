"""Transport state display and serialization utilities.

Pure functions for handling transport display names and state visualization.
"""

from __future__ import annotations

from collections.abc import Iterable

from app.mission.models import (
    Transport,
    TransportState,
)

# Display names for transport bands
TRANSPORT_DISPLAY = {
    Transport.X: "X-Band",
    Transport.KA: "CommKa",
    Transport.KU: "StarShield",
}

# List of transport column names in standard order
STATE_COLUMNS = [
    TRANSPORT_DISPLAY[Transport.X],
    TRANSPORT_DISPLAY[Transport.KA],
    TRANSPORT_DISPLAY[Transport.KU],
]

# Status colors for route visualization and legends
# Using standard traffic light colors for clear status indication
STATUS_COLORS = {
    "nominal": "#2ecc71",  # Green
    "sof": "#0284c7",  # Blue
    "degraded": "#ffff00",  # Yellow
    "critical": "#e74c3c",  # Red
    "unknown": "#95a5a6",  # Gray (fallback)
}


def serialize_transport_list(transports: Iterable[Transport]) -> str:
    """Convert a list of transports to a comma-separated display string.

    Args:
        transports: Iterable of Transport enum values

    Returns:
        Comma-separated transport display names
    """
    labels: list[str] = []
    for transport in transports:
        if isinstance(transport, Transport):
            labels.append(TRANSPORT_DISPLAY.get(transport, transport.value))
        else:
            labels.append(str(transport))
    return ", ".join(labels)


def display_transport_state(state: TransportState) -> str:
    """Convert a transport state to display text.

    Args:
        state: The transport state to display

    Returns:
        Display text for the transport state
    """
    return state.value.upper()
