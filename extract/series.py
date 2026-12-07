"""The FRED series this project pulls. Add or remove series here; everything downstream reads this list."""

SERIES = {
    "UNRATE":        "Unemployment rate (monthly)",
    "SAHMREALTIME":  "Sahm Rule recession indicator, real-time (monthly)",
    "USREC":         "NBER recession flag, 1 = recession (monthly)",
    "ICSA":          "Initial jobless claims (weekly, weeks end Saturday)",
    "T10Y3M":        "10-year minus 3-month Treasury spread (daily)",
    "BAMLH0A0HYM2":  "ICE BofA US high-yield option-adjusted spread (daily)",
}
