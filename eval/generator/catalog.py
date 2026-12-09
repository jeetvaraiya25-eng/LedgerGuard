"""Fictional counterparties. None of these names are real customers or vendors."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Party:
    """One fictional counterparty and two lookalikes used by different scenarios."""

    canonical: str
    fuzzy: str
    similar: str


PARTIES = (
    Party("Harbor Pine Supply", "Harbor Pine Supply LLC", "Harbor Pine Services"),
    Party("Cinder Route Logistics", "Cinder Route Logistic", "Cinder Route Lighting"),
    Party("Marrow Street Bakery", "Marrow St Bakery", "Marrow Street Brewery"),
    Party("Lowell Glassworks", "Lowell Glass Works", "Lowell Glass Studio"),
    Party("Brindle Paper Co", "Brindle Paper Company", "Brindle Paper Mill"),
    Party("Sable Orchard Goods", "Sable Orchard", "Sable Orchard Market"),
    Party("Quinlan Field Instruments", "Quinlan Field Instrument", "Quinlan Field Audio"),
    Party("Westmere Tinware", "Westmere Tin Ware", "Westmere Tin Shop"),
    Party("Pellham Dry Goods", "Pellham Drygoods", "Pellham Dry Cleaners"),
    Party("Ashford Kiln Studio", "Ashford Kiln", "Ashford Kiln Supply"),
    Party("Redcliff Canvas", "Redcliff Canvas Co", "Redcliff Canopy"),
    Party("Mossglen Nurseries", "Mossglen Nursery", "Mossglen Nutrition"),
    Party("Tindal Rope and Twine", "Tindal Rope & Twine", "Tindal Ropewalk"),
    Party("Vesper Lamp Company", "Vesper Lamp Co", "Vesper Lamp Repair"),
    Party("Hollis Meter Works", "Hollis Meterworks", "Hollis Meter Lab"),
    Party("Dunwick Woolens", "Dunwick Woolen", "Dunwick Wool Shop"),
    Party("Carrow Spice Traders", "Carrow Spice Trader", "Carrow Spice Market"),
    Party("Elmside Print Room", "Elm Side Print Room", "Elmside Print Shop"),
    Party("Northveer Hardware", "Northveer Hardware LLC", "Northveer Homewares"),
    Party("Bramble Cork Supply", "Bramble Cork", "Bramble Cork Retail"),
    Party("Ivyreach Linens", "Ivy Reach Linens", "Ivyreach Linen Care"),
    Party("Kestrel Bolt Depot", "Kestrel Bolt", "Kestrel Bolt Lab"),
    Party("Yarrow Clay Collective", "Yarrow Clay", "Yarrow Clay Studio"),
    Party("Fenn Stationers", "Fenn Stationer", "Fenn Stationery Hall"),
)
