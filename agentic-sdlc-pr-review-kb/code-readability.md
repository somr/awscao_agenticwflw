# Code readability rules

## NAMING-1 - [MANDATORY] Readability. Identifiers are full, self-explanatory names

### Applicable files

- `app/**/*.py`
- `app/**/*.js`
- `app/**/*.scala`

### Rule description

Names of variables, parameters, functions, methods, classes, constants and modules use whole words that say what the
thing is or does. They are not acronyms, abbreviations or single letters that the reader has to decode.

A name may contain a term that is better known in its short form than spelled out, such as `id`, `url`, `http`,
`json`, `sql`, `uuid` or `iban`. A loop index (`index`, or `i` in a loop of at most three lines) is also allowed. Any
other short form is a violation, including ones that are common inside the team (`amt`, `txn`, `cust`, `cfg`,
`mgr`).

The rule applies to names that the change adds or renames. Existing names that the change only uses are not findings.

### Why we have the rule

Code is read far more often than it is written, often by someone who did not write it or by an agent that has none
of the author's context. A full name explains itself at every place it is used. An acronym needs the reader to find
its definition, guess it, or ask. A wrong guess (`pmt` as payment or as payment method) leads to defects that look
like correct code.

### Examples: bad

```python
def calc_fee(amt, cur, txn_typ):
    r = get_rt(cur)
    fa = amt * r
    if txn_typ == "INTL":
        fa += INTL_SURCH
    return fa
```

```python
class PmtMgr:
    def proc(self, req):
        ...
```

### Examples: good

```python
def calculate_fee(amount, currency, transaction_type):
    exchange_rate = get_exchange_rate(currency)
    fee = amount * exchange_rate
    if transaction_type == "INTERNATIONAL":
        fee += INTERNATIONAL_SURCHARGE
    return fee
```

```python
class PaymentProcessor:
    def process(self, payment_request):
        ...
```

```python
def find_customer_by_id(customer_id):
    ...
```
