"""Curated Canadian funding starter organizations and official program pages."""

STARTERS = [
    ("Business Development Bank of Canada", "https://www.bdc.ca", "Public lender", "BDC Business Financing", "Loan", "https://www.bdc.ca/en/financing/financing-faq", "bdc.ca"),
    ("Futurpreneur Canada", "https://futurpreneur.ca", "Community lender", "Futurpreneur Startup Program", "Loan", "https://futurpreneur.ca/en/offering/core-startup/", "futurpreneur.ca"),
    ("Canada Small Business Financing Program", "https://ised-isde.canada.ca", "Government program", "Canada Small Business Financing Program", "Loan", "https://ised-isde.canada.ca/site/canada-small-business-financing-program/en/canada-small-business-financing-program/find-loan-your-small-business", "ised-isde.canada.ca"),
    ("RBC Royal Bank", "https://www.rbcroyalbank.com", "Bank", "RBC Business Loans and Lines of Credit", "Loan", "https://www.rbcroyalbank.com/business/loans/index.html", "rbcroyalbank.com"),
    ("TD Canada Trust", "https://www.td.com/ca/en/business-banking", "Bank", "TD Small Business Lending", "Loan", "https://www.td.com/ca/en/business-banking/small-business/credit/borrowing", "td.com"),
    ("BMO Canada", "https://www.bmo.com/en-ca/main/business/", "Bank", "BMO Business Loans", "Loan", "https://www.bmo.com/en-ca/main/business/loans-mortgages/overview/", "bmo.com"),
    ("CIBC", "https://www.cibc.com/en/business.html", "Bank", "CIBC Business Loans and Lines of Credit", "Loan", "https://www.cibc.com/en/business/loans-and-lines-of-credit.html", "cibc.com"),
    ("Scotiabank", "https://www.scotiabank.com/ca/en/business-banking.html", "Bank", "Scotiabank Small Business Credit", "Loan", "https://www.scotiabank.com/ca/common/pdf/misc/corporation-sb-credit.pdf", "scotiabank.com"),
    ("Atlantic Canada Opportunities Agency", "https://www.canada.ca/en/atlantic-canada-opportunities.html", "Government program", "ACOA Business Development Program", "Grant or contribution", "https://www.canada.ca/en/atlantic-canada-opportunities/services/business-development-program.html", "canada.ca"),
    ("Community Futures / CBDCs", "https://communityfuturescanada.ca", "Community lender", "Community Futures and CBDC Financing", "Loan", "https://www.canada.ca/en/atlantic-canada-opportunities/services/community-futures.html", "canada.ca"),
    ("FedDev Ontario", "https://feddev-ontario.canada.ca", "Government program", "FedDev Ontario Business Funding", "Grant or contribution", "https://feddev-ontario.canada.ca/en/funding-southern-ontario/funding-businesses-southern-ontario-how-apply", "feddev-ontario.canada.ca"),
    ("PacifiCan", "https://www.canada.ca/en/pacific-economic-development.html", "Government program", "PacifiCan Business Scale-up and Productivity", "Grant or contribution", "https://www.canada.ca/content/dam/ped-dep/documents/services/funding/bsp/program-applicant-guide.pdf", "canada.ca"),
    ("NRC Industrial Research Assistance Program", "https://nrc.canada.ca/en/support-technology-innovation", "Government program", "NRC IRAP Financial Support", "Grant or contribution", "https://www.nrc.canada.ca/en/support-technology-innovation/financial-support-technology-innovation", "nrc.canada.ca"),
    ("Export Development Canada", "https://www.edc.ca", "Export finance", "EDC Direct Lending", "Loan", "https://www.edc.ca/en/solutions/financing/direct-lending.html", "edc.ca"),
    ("MaRS Discovery District", "https://www.marsdd.com", "Venture support", "MaRS Capital Program", "Equity", "https://www.marsdd.com/startups/capital-program/", "marsdd.com"),
]


def seed():
    import frappe

    for org, website, kind, channel, channel_type, url, domain in STARTERS:
        org_id = frappe.db.get_value("Funding Organization", {"organization_name": org, "business_id": ["is", "not set"]}, "name")
        if not org_id:
            frappe.get_doc(
                doctype="Funding Organization",
                organization_name=org,
                website=website,
                organization_type=kind,
                curated=1,
                active=1,
            ).insert(ignore_permissions=True)
            org_id = frappe.db.get_value("Funding Organization", {"organization_name": org, "business_id": ["is", "not set"]}, "name")
        if not frappe.db.exists("Funding Channel", {"channel_name": channel, "business_id": ["is", "not set"]}):
            frappe.get_doc(
                doctype="Funding Channel",
                channel_name=channel,
                organization=org_id,
                channel_type=channel_type,
                official_url=url,
                official_domains=domain,
                source_state="Needs research",
            ).insert(ignore_permissions=True)
