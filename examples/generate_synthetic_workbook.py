"""Build a completely fictional regional field coverage sample. No real contacts or IDs."""
from pathlib import Path
from openpyxl import Workbook
from datetime import date
import sys

# Placeholder identifiers deliberately not represented as valid credentials.
# Indian fake pattern examples have impossible status/state/dummy all-zero components;
# reserved IANA examples and North American/UK drama phone ranges only. Others are
# textual "DEMO" placeholders to test schema masking, not government validation.
GROUPS = [
("India tax", [
("Name","Synthetic Person Alpha"),("PAN","ZZZZZ0000Z"),("TAN","ZZZZ00000Z"),
("GSTIN","00ZZZZZ0000Z0Z0"),("PT","DEMO-PT-001"),("PTEC Number","DEMO-PTEC-001"),
("PTRC Number","DEMO-PTRC-001"),("FTIN","DEMO-FTIN-001"),("CIN","DEMO-CIN-001"),
("LLPIN","DEMO-LLPIN-001"),("DIN","DEMO-DIN-001"),("Foreign Tax Identification Number","DEMO-FOREIGN-001")]),
("India payroll and ID",[
("Employee Name","Synthetic Person Beta"),("Employee ID","DEMO-EMP-001"),
("ESI","DEMO-ESI-001"),("ESIC Employer Code","DEMO-ESIC-EMPLOYER-001"),
("ESI IP Number","DEMO-ESI-IP-001"),("PF","DEMO-PF-001"),("PF Member ID","DEMO-EPFO-001"),
("UAN","DEMO-UAN-001"),("Aadhaar Number","1111 1111 1111"),("Voter ID","DEMO-EPIC-001"),
("Passport Number","DEMO-PASSPORT-001"),("Driving Licence","DEMO-DL-001"),
("Ration Card Number","DEMO-RATION-001"),("Visa Number","DEMO-VISA-001")]),
("Contact and personal",[
("Full Name","Synthetic Person Gamma"),("DOB",date(1990,1,1)),("Gender","Fictional gender"),
("Age",36),("Marital Status","Synthetic status"),("Nationality","Example nationality"),
("Father Name","Synthetic Parent A"),("Mother Name","Synthetic Parent B"),
("Email","gamma@example.com"),("Personal Email","gamma.alt@example.invalid"),
("Mobile","+91 00000 00000"),("Phone No","+1 202-555-0100"),("WhatsApp Number","+44 7700 900123"),
("Emergency Contact Number","+1 202-555-0101"),("Address","0 Fictional Lane, Example City"),
("Permanent Address","0 Imaginary Road, Test District"),("Postal Code","000000"),
("Mother Name","Synthetic Parent B")]),
("Bank and payments",[
("Account Holder","Synthetic Person Delta"),("Bank Account Number","DEMO-ACCOUNT-001"),
("IBAN","DEMO-IBAN-001"),("IFSC","ZZZZ0000000"),("SWIFT BIC","DEMO-BIC-001"),
("Routing Number","DEMO-ROUTING-001"),("MICR","DEMO-MICR-001"),("Sort Code","DEMO-SORT-001"),
("UPI ID","demo@example.invalid"),("Card Number","0000000000000000"),
("Policy Number","DEMO-POLICY-001"),("Demat ID","DEMO-DEMAT-001"),
("Trading Account ID","DEMO-TRADING-001"),("Wallet Address","DEMO-WALLET-001")]),
("US UK Canada AU",[
("SSN","000-00-0000"),("EIN","00-0000000"),("ITIN","DEMO-ITIN-001"),
("UK NINO","DEMO-NINO-001"),("UK UTR","DEMO-UTR-001"),("Canada SIN","DEMO-SIN-001"),
("Canada Business Number","DEMO-BN-001"),("TFN","DEMO-TFN-001"),("ABN","DEMO-ABN-001"),
("ACN","DEMO-ACN-001")]),
("Europe Asia other regions",[
("EU VAT Number","DEMO-EUVAT-001"),("German Steuer ID","DEMO-DE-TAX-001"),
("French Tax Number","DEMO-FR-TAX-001"),("SIRET","DEMO-SIRET-001"),
("Codice Fiscale","DEMO-IT-FISCAL-001"),("NIF","DEMO-NIF-001"),("NIE","DEMO-NIE-001"),
("UAE TRN","DEMO-TRN-001"),("Singapore UEN","DEMO-UEN-001"),("NRIC","DEMO-NRIC-001"),
("Japan My Number","DEMO-MYNUMBER-001"),("China TIN","DEMO-CN-TIN-001"),
("HKID","DEMO-HKID-001"),("Brazil CPF","DEMO-CPF-001"),("Brazil CNPJ","DEMO-CNPJ-001"),
("Mexico RFC","DEMO-RFC-001"),("Mexico CURP","DEMO-CURP-001"),
("South Africa Tax Number","DEMO-ZA-TAX-001"),("New Zealand IRD","DEMO-NZ-IRD-001")])
]
FIN=[("Gross Receipts",123456.75),("Tax Paid",1234.50),("Date",date(2026,4,1))]
def generate(path):
    w=Workbook();w.remove(w.active)
    for title,fields in GROUPS:
        s=w.create_sheet(title)
        s.append(["SYNTHETIC TRAINING DATA ONLY — NEVER REAL IDENTIFIERS"])
        gs=fields+FIN
        s.append([name for name,_ in gs])
        s.append([v for _,v in gs])
    s=w.create_sheet("Report layouts")
    s["A1"]="SYNTHETIC REPORT ONLY"
    s.merge_cells("A2:B2");s["A2"]="Client Name";s["C2"]="Synthetic Person Alpha"
    s["A3"]="Client code";s["B3"]="DEMO-CLIENT-001";s["C3"]="Amount";s["D3"]=250
    s["A4"]="PAN: ZZZZZ0000Z"
    s["A5"]="Synthetic Person Alpha (ZZZZZ0000Z)"
    s["A6"]="Customer Name";s["A7"]="Synthetic Person Omega"
    s["A8"]="Unknown opaque label";s["B8"]="DEMO-UNKNOWN-DO-NOT-EXPOSE"
    s["C8"]=345
    s["A9"]="Name of the Deductor";s["B9"]="TAN / PAN";s["C9"]="TDS deducted"
    s["A10"]="Synthetic Person Alpha";s["B10"]="ZZZZ00000Z";s["C10"]=12
    s["A11"]="Name of the Deductor";s["B11"]="TAN / PAN";s["C11"]="TDS deducted"
    s["A12"]="Synthetic Person Alpha";s["B12"]="ZZZZZ0000Z";s["C12"]=34
    s["C13"]="=C10+C12"
    h=w.create_sheet("Hidden fixture");h.sheet_state="hidden";h["A1"]="SYNTHETIC HIDDEN VALUE"
    w.save(path)
if __name__=="__main__":
    generate(Path(sys.argv[1] if len(sys.argv)>1 else "comprehensive-synthetic.xlsx"))
