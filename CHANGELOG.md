# CHANGELOG

<!-- version list -->

## v1.5.0 (2026-12-05)

### Bug Fixes

- Expose purchase total/date on installments and harden card edge cases
  ([`6489151`](https://github.com/jvpereirarocha/fintracker/commit/6489151996e9ae18a8154b5b39714c29f9b27132))

- Keep one invoice cycle per month when the due day is clamped
  ([`ebc6b4b`](https://github.com/jvpereirarocha/fintracker/commit/ebc6b4b5e594a888c2154febe38c3104dd099a13))

- Reject non-text and oversized account values, let PATCH clear nickname
  ([`284e156`](https://github.com/jvpereirarocha/fintracker/commit/284e15626bca4f113e8221cd2f921141a407c31e))

### Documentation

- Add banks and bank accounts to the API contract
  ([`3146f56`](https://github.com/jvpereirarocha/fintracker/commit/3146f563a6b91fd4073a435ea16974757c7f2a79))

- Add credit cards and invoices to the API contract
  ([`e9cbeb9`](https://github.com/jvpereirarocha/fintracker/commit/e9cbeb9b33666817fa9e025543b48c7e006affa3))

- Add payment methods, installments and invoice payment to the API contract
  ([`3c0c38c`](https://github.com/jvpereirarocha/fintracker/commit/3c0c38c9d5ee52e8617cf9503ea01165816849b0))

- Clarify how the invoice due month is chosen
  ([`4132ce0`](https://github.com/jvpereirarocha/fintracker/commit/4132ce02c25bd795b8447094acefa5ad835faaed))

- Document purchase fields, PUT of installments and 409 on transactions
  ([`5296683`](https://github.com/jvpereirarocha/fintracker/commit/5296683344fdf62adb5fea5313b28db14352aca7))

### Features

- Add bank account endpoints
  ([`9ad8638`](https://github.com/jvpereirarocha/fintracker/commit/9ad86389bcf6ed9eab7a58dba97df5585f30a878))

- Add bank account table and repository
  ([`45c6c55`](https://github.com/jvpereirarocha/fintracker/commit/45c6c55d60cad4c43dea1c84380ca214b4808dac))

- Add bank account use cases
  ([`e8175de`](https://github.com/jvpereirarocha/fintracker/commit/e8175def77a857d9c118d590faee3c07c5c8a1ba))

- Add bank and account domain types
  ([`2de6279`](https://github.com/jvpereirarocha/fintracker/commit/2de6279149b8f40d7003b4a9c03073bc70a1dd76))

- Add card and invoice domain types and cycle calculation
  ([`7218eb2`](https://github.com/jvpereirarocha/fintracker/commit/7218eb20aaef4803f4173c71dae08f210421842c))

- Add card and invoice repositories
  ([`e49e329`](https://github.com/jvpereirarocha/fintracker/commit/e49e329b3701c0171fcfba43ed98a503207c9400))

- Add credit card and invoice endpoints
  ([`3f7b610`](https://github.com/jvpereirarocha/fintracker/commit/3f7b610ac6576db8552223b4487ba9628ea4a903))

- Add credit card and invoice tables
  ([`618e19d`](https://github.com/jvpereirarocha/fintracker/commit/618e19da83ceeaab3264f1cf005c128ab2a51d29))

- Add credit card use cases and block deleting accounts with cards
  ([`190b18c`](https://github.com/jvpereirarocha/fintracker/commit/190b18c953640c78dd9e998193e27c578d7ebc76))

- Add endpoint to list and search banks
  ([`9ed9e26`](https://github.com/jvpereirarocha/fintracker/commit/9ed9e269444688edbfcaf4cb8cd4ac57627d1ee2))

- Add invoice listing use cases
  ([`5ae3b13`](https://github.com/jvpereirarocha/fintracker/commit/5ae3b13a535e8fb5987a074881d74e94beaa2cee))

- Add payment method rules and installment calculation
  ([`388eb00`](https://github.com/jvpereirarocha/fintracker/commit/388eb00fd9b261d6410552e59cbe0d116ec0d622))

- Add payment method, account, card and installment columns to transactions
  ([`934f71b`](https://github.com/jvpereirarocha/fintracker/commit/934f71b73e2bf4c3a7caed40733a7ba58aee2620))

- Compute account balance from transactions and paid invoices
  ([`1475fac`](https://github.com/jvpereirarocha/fintracker/commit/1475fac4bcbbbba065392bfecc771ac2147a26b5))

- List linked cards on account responses
  ([`30d46ac`](https://github.com/jvpereirarocha/fintracker/commit/30d46ac3014d03c940f695cc39a583690f99b8ed))

- Pay credit card invoices
  ([`643f660`](https://github.com/jvpereirarocha/fintracker/commit/643f660f3cc439745a8e33f161b3839de7084574))

- Payment method, card and installments in transaction endpoints
  ([`e118c9f`](https://github.com/jvpereirarocha/fintracker/commit/e118c9fc013a4c7ddfea5593174c59c209514d3c))

- Payment methods and installments in transaction use cases
  ([`ba1dd40`](https://github.com/jvpereirarocha/fintracker/commit/ba1dd407a0c0651ab190517632c95815e86866b6))

- Show installment and purchase total on invoice purchases
  ([`9a44d17`](https://github.com/jvpereirarocha/fintracker/commit/9a44d17ad4aae6244c76a10843bde71246c4d59a))

- Sync Brazilian bank list from BrasilAPI
  ([`0837e23`](https://github.com/jvpereirarocha/fintracker/commit/0837e23704bb36d82642ef1ba45ab7888df86e21))

- Write transactions atomically with invoice allocation
  ([`9a87a79`](https://github.com/jvpereirarocha/fintracker/commit/9a87a7928888c5693cd3484223e4813d8e3ce222))


## v1.4.1 (2026-11-09)

### Bug Fixes

- Log the path of plain Starlette routes instead of "unmatched"
  ([`e9a8b6d`](https://github.com/jvpereirarocha/fintracker/commit/e9a8b6dbd1cf1d5adf0b72ab06a56396a5678c8d))


## v1.4.0 (2026-11-09)

### Bug Fixes

- Keep SQL parameter values out of error logs
  ([`a369942`](https://github.com/jvpereirarocha/fintracker/commit/a369942d8615fcfa5ea762212d7a601191fab270))

### Features

- Log one JSON line per API request
  ([`40075fe`](https://github.com/jvpereirarocha/fintracker/commit/40075feb8d2450ee3761a566db7ff745422d69a9))


## v1.3.0 (2026-11-09)

### Bug Fixes

- **build**: Show pytest output when running make test in a terminal
  ([`af1396b`](https://github.com/jvpereirarocha/fintracker/commit/af1396b8303efb67b1788403ed2308b462af7ffd))

### Build System

- Add dockerized test environment and Makefile
  ([`ebbc4ff`](https://github.com/jvpereirarocha/fintracker/commit/ebbc4ff40535f7f321a62ea32d43b6f316e3be8a))

### Documentation

- Add OpenAPI spec including dashboard chart endpoints
  ([`55259df`](https://github.com/jvpereirarocha/fintracker/commit/55259dfd7a1c5a8ce2f444d1900db0965bcfab7f))

- Use a generic username in the OpenAPI example
  ([`b0c5e92`](https://github.com/jvpereirarocha/fintracker/commit/b0c5e92018a7849ad0add6f412b4f2b5de7d32a7))

### Features

- Add dashboard chart endpoints for monthly totals and expenses by category
  ([`ba653bc`](https://github.com/jvpereirarocha/fintracker/commit/ba653bc5efd3b9bf04f1319bab869cceb02bb4c0))


## v1.2.0 (2026-11-05)

### Features

- Add orderBy to transaction listing and break ties by id
  ([`3daf525`](https://github.com/jvpereirarocha/fintracker/commit/3daf525ef57279aa92a24b5164a86f106bbb40f1))


## v1.1.0 (2026-11-04)

### Bug Fixes

- Formatting files
  ([`6583c1d`](https://github.com/jvpereirarocha/fintracker/commit/6583c1d4bd6e69ee7023c8452e1bb1cda3af03cf))

- Scope expense unique index per user and return 409 on duplicates
  ([#2](https://github.com/jvpereirarocha/fintracker/pull/2),
  [`f950fb5`](https://github.com/jvpereirarocha/fintracker/commit/f950fb5be6a86e59162cd4fbde24d929d2922327))

### Documentation

- Add CLAUDE.md file in my project
  ([`0534138`](https://github.com/jvpereirarocha/fintracker/commit/0534138b7ce06b8d16330aa7e8ba3703989e6a9a))

### Features

- Implementing release versioning
  ([`2eee0d8`](https://github.com/jvpereirarocha/fintracker/commit/2eee0d84d35a422b583497eea158ac43de18506c))


## v1.0.0 (2026-04-26)

- Initial Release
