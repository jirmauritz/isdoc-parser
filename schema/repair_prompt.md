The previously generated ISDOC XML has validation errors. Please fix these errors and return the corrected XML.

IMPORTANT REMINDERS:
- Element order MUST match the XSD schema exactly.
- All elements must be in namespace http://isdoc.cz/namespace/2013 (default namespace on root).
- BooleanType only allows "true" or "false" (not "0" or "1").
- ElectronicPossibilityAgreementReference is REQUIRED.
- BankAccount group needs: ID, BankCode, Name, IBAN, BIC (all required).
- TaxSubTotal requires ALL of: TaxableAmount, TaxAmount, TaxInclusiveAmount, AlreadyClaimedTaxableAmount, AlreadyClaimedTaxAmount, AlreadyClaimedTaxInclusiveAmount, DifferenceTaxableAmount, DifferenceTaxAmount, DifferenceTaxInclusiveAmount, TaxCategory.

Validation errors:
{errors}

Previous XML:
{xml}

Return ONLY the corrected XML, no explanations, no markdown code fences.

