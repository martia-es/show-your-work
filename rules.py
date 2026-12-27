"""Invented product conditions of a pretend bank. Stored once in shared memory so every agent can read them."""
RULES = [
    # Online account
    "Policy: the online account has no maintenance fee and no minimum balance. It is opened and managed only from the app or the website, and branch services are not included.",
    "Policy: the online account can be opened by residents aged 18 or older. Identity is checked with a valid ID document and a short video call before the account can be used.",
    "Policy: the online account pays no interest on the balance. Customers who want interest must move money to the savings account, which is a separate product.",
    "Policy: each customer can have only one online account as main holder. A second holder can be added from the app, and both holders must sign the request.",
    "Policy: to close the online account the balance must be zero and there must be no pending payments or active loans linked to it. Closing is free and takes up to 5 business days.",
    "Policy: overdrafts are not allowed on the online account. A payment that would leave a negative balance is rejected, and the bank charges nothing for the rejection.",
    # Bizum and transfers
    "Policy: Bizum transfers are free and limited to 1000 euros each, with a minimum of 0.50 euros. The recipient needs a phone number registered in Bizum.",
    "Policy: a Bizum is instant and the sender cannot cancel it once confirmed. If it went to the wrong number, the customer must ask the recipient to return it or open a claim with a person at the bank.",
    "Policy: every Bizum needs the explicit confirmation of the customer. Assistants can prepare it but can never send it on their own.",
    "Policy: standard SEPA transfers in euros are free and arrive in 1 business day. Instant transfers are also free but limited to 5000 euros each.",
    "Policy: transfers outside the SEPA area cost 0.5 percent of the amount, with a minimum of 15 euros, and can take up to 4 business days.",
    "Policy: recurring payments and direct debits can be cancelled from the app at least one business day before the charge date. A charged direct debit can be returned within 8 weeks.",
    # Cards
    "Policy: the debit card linked to the online account is free. A replacement for a lost or damaged card costs 6 euros and arrives in 7 to 10 business days.",
    "Policy: a lost or stolen card must be blocked from the app immediately. Charges made after blocking are never paid by the customer.",
    "Policy: cash withdrawals with the debit card are free at the bank's own ATMs. At other ATMs the first 2 withdrawals each month are free and the rest cost 1.50 euros each.",
    "Policy: card payments in a currency other than euro carry a 2 percent exchange fee.",
    "Policy: the daily card limit is 1500 euros for payments and 600 euros for cash. The customer can lower it from the app; raising it needs approval by a person.",
    # Personal loans
    "Policy: to request a personal loan the customer must have the salary paid into the account. Self-employed customers need 12 months of regular income in the account instead.",
    "Policy: personal loans go from 1000 to 15000 euros and are always approved or rejected by a person. An assistant only explains conditions and records the request.",
    "Policy: personal loans are repaid monthly over 12 to 84 months. The interest rate is fixed for the whole loan and is communicated in writing before signing.",
    "Policy: the reference interest rate of a personal loan is 6.9 percent TIN. The final rate depends on the study of each request and no assistant can promise it.",
    "Policy: a personal loan can be repaid early, fully or partly, with a fee of 0.5 percent of the amount repaid if less than one year remains, and 1 percent otherwise.",
    "Policy: a loan request is normally answered within 3 business days. The customer may be asked for the last payslips or the latest tax return.",
    "Policy: the customer can withdraw from a signed loan within 14 calendar days, returning the money plus the interest of the days used.",
    "Policy: loans for buying a home are not personal loans. Mortgage questions must be passed to a person specialised in mortgages.",
    # Savings, security and claims
    "Policy: the savings account pays 1.5 percent yearly interest, credited monthly, with free and immediate withdrawals to the online account.",
    "Policy: deposits in the accounts are covered by the Deposit Guarantee Fund up to 100000 euros per holder.",
    "Policy: the bank never asks for passwords, PINs or codes by phone, message or chat. A customer who has shared one must change it and report it at once.",
    "Policy: a payment the customer did not authorise must be reported as soon as it is seen and at most 13 months after it. A person reviews every case.",
    "Policy: claims are presented in writing from the app and answered within 15 business days. If the customer disagrees, the claim can be taken to the Bank of Spain.",
]
