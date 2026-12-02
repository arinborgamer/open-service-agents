# Setup validation

`Set Up Payments.cmd` runs a read-only check for the Whop API key and workspace ID. It does not edit `.env`, display secrets, or make a provider request. Payment adapter tests use mocked HTTP calls only.

The local workspace is not a public host. Live checkout still needs provider/account/product approval, explicit owner activation, an HTTPS backend, webhook signing configuration, email delivery setup, creator permission and operational review. A successful code test does not establish sales, tax compliance, or payout.
