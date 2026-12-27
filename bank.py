"""A pretend bank: the official data. Every person, number and amount is invented. No money is ever moved."""


class Bank:
    def __init__(self):
        self.customer = "Ana Test"
        self.balance = 1250.00
        self.salary_paid_in = False  # "nomina domiciliada"
        self.products = ["Online account"]
        self.movements = ["-650.00 Rent (Bizum to 600000001)", "-42.30 Supermarket", "+900.00 Transfer received"]
        self.loan_requests: list[dict] = []

    def summary(self) -> str:
        return (f"Customer: {self.customer}\nBalance: {self.balance:.2f} EUR\nProducts: {', '.join(self.products)}\n"
                f"Salary paid into this account: {'yes' if self.salary_paid_in else 'no'}\n"
                "Latest movements:\n" + "\n".join(f"- {m}" for m in self.movements))

    def check_bizum(self, phone: str, amount: float) -> str:
        """Why this Bizum cannot be sent, or an empty string if it can. Code decides this, never the model."""
        if not (phone.isdigit() and len(phone) == 9):
            return "The phone number must have 9 digits."
        if not 0 < amount <= 1000:
            return "A Bizum must be between 0.01 and 1000 EUR."
        if amount > self.balance:
            return "Not enough balance."
        return ""

    def send_bizum(self, phone: str, amount: float, concept: str) -> str:
        problem = self.check_bizum(phone, amount)
        if problem:
            return problem
        self.balance = round(self.balance - amount, 2)
        self.movements.insert(0, f"-{amount:.2f} {concept} (Bizum to {phone})")
        return f"Bizum of {amount:.2f} EUR sent to {phone}. New balance: {self.balance:.2f} EUR."

    def request_loan(self, amount: float, purpose: str) -> str:
        """Only records the request: a person decides."""
        self.loan_requests.append({"amount": amount, "purpose": purpose, "status": "waiting for a person"})
        return f"Loan request of {amount:.2f} EUR recorded. A person will review it."
