from __future__ import annotations

from typing import Dict, List, Type

from .base import BaseScraper
from .hkex_buybacks import HKEXBuybacksScraper
from .ccass_holdings import CCASSHoldingsScraper
from .hkma_efbs import HKMAEFBSScraper
from .sdi_director_dealings import SDIDirectorDealingsScraper
from .hkia_flights import HKIAFlightsScraper
from .immd_passengers import ImmDPassengersScraper
from .land_registry import LandRegistryScraper
from .transport_stats import TransportStatsScraper
from .cpi_indices import CPIIndicesScraper
from .energy_imports import EnergyImportsScraper
from .sfc_licensees import SFCLicenseesScraper
from .hklawsoc_solicitors import HKLawSocSolicitorsScraper
from .hkcr_companies import HKCRCompaniesScraper
from .ukch_companies import UKCHCompaniesScraper
from .listings_quotes import ListingsQuotesScraper
from .treasury_accounts import TreasuryAccountsScraper
from .housing_stats import HousingStatsScraper
from .financial_reports import FinancialReportsScraper
from .judgments import JudgmentsScraper
from .hkex_dod import HKEXDoDScraper
from .listing_apps import ListingAppsScraper


def registry() -> Dict[str, BaseScraper]:
    scrapers: Dict[str, BaseScraper] = {}
    for cls in [
        HKEXBuybacksScraper,
        CCASSHoldingsScraper,
        HKMAEFBSScraper,
        SDIDirectorDealingsScraper,
        HKIAFlightsScraper,
        ImmDPassengersScraper,
        LandRegistryScraper,
        TransportStatsScraper,
        CPIIndicesScraper,
        EnergyImportsScraper,
        SFCLicenseesScraper,
        HKLawSocSolicitorsScraper,
        HKCRCompaniesScraper,
        UKCHCompaniesScraper,
        ListingsQuotesScraper,
        TreasuryAccountsScraper,
        HousingStatsScraper,
        FinancialReportsScraper,
        JudgmentsScraper,
        HKEXDoDScraper,
        ListingAppsScraper,
    ]:
        s = cls()
        scrapers[s.key] = s
    return scrapers
