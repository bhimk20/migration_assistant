"""Provider-neutral size matching against a catalog list."""


def candidates(sizes: list[dict], vcpu: float = 0, ram_gb: float = 0) -> list[dict]:
    """Sizes meeting the requirement, smallest first (by vcpu, then ram_gb).

    Callers should price the first few candidates and pick the cheapest.
    Returns [] when nothing is big enough.
    """
    fits = [s for s in sizes if s.get("vcpu", 0) >= vcpu and s.get("ram_gb", 0) >= ram_gb]
    return sorted(fits, key=lambda s: (s.get("vcpu", 0), s.get("ram_gb", 0)))
