# Core rules

Rules that ship with the workflows and apply to every project. A project can switch one off, with a reason, in
`core_rules.disabled`; see agentic-sdlc-docs/reference/project-rules.md.

## CORE-1 - [MANDATORY] Maintainability. No change-history comments in the code

### Applicable files

- `**/*.py`
- `**/*.java`
- `**/*.kt`
- `**/*.scala`
- `**/*.js`
- `**/*.jsx`
- `**/*.mjs`
- `**/*.cjs`
- `**/*.ts`
- `**/*.tsx`
- `**/*.cs`
- `**/*.go`
- `**/*.c`
- `**/*.h`
- `**/*.cpp`
- `**/*.hpp`
- `**/*.php`
- `**/*.rb`
- `**/*.rs`
- `**/*.swift`

### Excluded files

- `**/node_modules/**`
- `**/vendor/**`
- `**/third_party/**`
- `**/generated/**`
- `**/dist/**`
- `**/*.min.js`

### Rule description

Comments describe the code as it is now: what it does when that is not obvious, and why it is written this way. They
never record how the code changed over time. That includes:

- dates of changes, removals or additions (`removed on 20-Jan`, `added 2024-03-02`);
- authors or tickets tied to a change (`changed by JS`, `fixed for PAY-123`);
- version markers (`v2: added retry`, `new logic`, `old behaviour`).

Not findings: licence and copyright headers; a deprecation notice that describes current behaviour
(`Deprecated: use parse_amount`); a ticket reference that explains why the code is the way it is now
(`Banks reject more than 35 characters, see PAY-123`). Old code kept as a comment is covered by CORE-2.

The rule applies to comments that the change adds or edits.

### Why we have the rule

Version control already records every change, with its author, date and reason, and keeps that record accurate.
History comments repeat it badly: they are never updated, they pile up, and after a few changes they describe code
that no longer exists. The reader has to work out which part of the comment is still true.

### Examples: bad

```python
# Changed by JS 2024-03-02: limit was 5000
if payment.amount > 10000:
    raise PaymentLimitExceeded(payment.amount)
```

```java
// v2: added currency check
if (!SUPPORTED_CURRENCIES.contains(payment.currency())) {
    throw new UnsupportedCurrencyException(payment.currency());
}
```

### Examples: good

```python
# Above this amount the bank requires a manual review.
if payment.amount > 10000:
    raise PaymentLimitExceeded(payment.amount)
```

## CORE-2 - [MANDATORY] Maintainability. No commented-out code

### Applicable files

- `**/*.py`
- `**/*.java`
- `**/*.kt`
- `**/*.scala`
- `**/*.js`
- `**/*.jsx`
- `**/*.mjs`
- `**/*.cjs`
- `**/*.ts`
- `**/*.tsx`
- `**/*.cs`
- `**/*.go`
- `**/*.c`
- `**/*.h`
- `**/*.cpp`
- `**/*.hpp`
- `**/*.php`
- `**/*.rb`
- `**/*.rs`
- `**/*.swift`

### Excluded files

- `**/node_modules/**`
- `**/vendor/**`
- `**/third_party/**`
- `**/generated/**`
- `**/dist/**`
- `**/*.min.js`

### Rule description

The change does not add code that is disabled by turning it into a comment: statements, declarations or blocks
that would compile or run if the comment markers were removed. Code that is no longer needed is deleted; code that
is not ready yet stays out of the change or sits behind a real switch (a feature flag or configuration).

Not findings: a usage example inside documentation (a docstring, Javadoc, KDoc, JSDoc or doc comment); tool
directives (`# type: ignore`, `// eslint-disable-next-line`, `#pragma`); a short expression quoted in an explanatory
comment (`# equivalent to price * quantity`).

The rule applies to comments that the change adds or edits.

### Why we have the rule

Commented-out code is never compiled, tested or updated, so it quickly stops matching the code around it. Readers
cannot tell whether it is a fix waiting to be enabled, a mistake or a leftover, and it is easy to mistake for live
code. Version control keeps every earlier version, so nothing is lost by deleting it.

### Examples: bad

```python
def total_price(unit_price, quantity):
    # discount = get_discount(customer)
    # return unit_price * quantity * (1 - discount)
    return unit_price * quantity
```

```typescript
export function formatAmount(amount: number): string {
  // return amount.toFixed(2);
  return new Intl.NumberFormat("en-GB", { minimumFractionDigits: 2 }).format(amount);
}
```

### Examples: good

```python
def total_price(unit_price, quantity):
    return unit_price * quantity
```

```python
def total_price(unit_price, quantity):
    """Price of a quantity of items.

    Example: total_price(2.5, 4) returns 10.0.
    """
    return unit_price * quantity
```

## CORE-3 - [NICE-TO-HAVE] Reusability. Generic helpers do not live in domain modules

### Applicable files

- `**/*.py`
- `**/*.java`
- `**/*.kt`
- `**/*.scala`
- `**/*.js`
- `**/*.jsx`
- `**/*.mjs`
- `**/*.cjs`
- `**/*.ts`
- `**/*.tsx`
- `**/*.cs`
- `**/*.go`

### Excluded files

- `**/node_modules/**`
- `**/vendor/**`
- `**/third_party/**`
- `**/generated/**`
- `**/dist/**`
- `**/*.min.js`
- `**/test/**`
- `**/tests/**`
- `**/__tests__/**`
- `**/test_*.py`
- `**/*_test.py`
- `**/*_test.go`
- `**/*Test.java`
- `**/*Tests.java`
- `**/*Test.kt`
- `**/*Test.scala`
- `**/*Spec.scala`
- `**/*.test.js`
- `**/*.test.ts`
- `**/*.test.tsx`
- `**/*.spec.js`
- `**/*.spec.ts`
- `**/*.spec.tsx`

### Rule description

A class, function or method that the change adds, and that handles only a technical concern, belongs in a shared
module rather than in a module that holds business logic. A technical concern is one that any part of the system
could need: logging, formatting, string, date, number or collection helpers, retries, caching, serialisation, or
wrappers around I/O, HTTP or a library.

Report a declaration only when all of these hold:

- the change adds it (a new class, function or method, or one in a new file); edits to existing declarations are
  not findings;
- it handles only a technical concern;
- it uses no domain types, constants or names (no `Order`, `Refund`, `Customer`, no business rule);
- it lives in a module, package or folder named after a business area (`payments/refunds`, `com.acme.orders`),
  not in a shared or technical one (`common`, `shared`, `util`, `utils`, `lib`, `support`, `infrastructure`,
  `platform`).

Say where it could go: an existing shared module in the repository when there is one, otherwise a new one.

Not findings: a helper that is generic in shape but encodes a business rule (a formatter for invoice numbers); code
that a framework requires in that place (a hook or callback the framework looks up by location); a repository that
has only one module.

### Why we have the rule

A generic helper hidden in a business module is invisible to the rest of the system. The next team that needs it
writes its own, and the copies drift apart. Moving it to a shared module when it is added is a small change; moving
it later means finding every copy and every caller.

### Examples: bad

```java
package com.acme.payments.refunds;

public class RefundService {
    // A logging helper added to a refund service: nothing in it is about refunds.
    private static void logElapsed(Logger logger, String operation, long startNanos) {
        logger.info("{} took {} ms", operation, (System.nanoTime() - startNanos) / 1_000_000);
    }
}
```

```python
# app/payments/refunds/service.py
def retry(function, attempts=3, delay_seconds=1.0):
    for attempt in range(attempts):
        try:
            return function()
        except ConnectionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay_seconds)
```

### Examples: good

```java
package com.acme.common.logging;

public final class Timing {
    public static void logElapsed(Logger logger, String operation, long startNanos) {
        logger.info("{} took {} ms", operation, (System.nanoTime() - startNanos) / 1_000_000);
    }
}
```

```python
# app/payments/refunds/service.py: specific to refunds, so it stays here.
def refund_reference(refund):
    return f"RF-{refund.payment_id}-{refund.sequence:03d}"
```

## CORE-4 - [NICE-TO-HAVE] Maintainability. A new TODO names a ticket or an owner

### Applicable files

- `**/*.py`
- `**/*.java`
- `**/*.kt`
- `**/*.scala`
- `**/*.js`
- `**/*.jsx`
- `**/*.mjs`
- `**/*.cjs`
- `**/*.ts`
- `**/*.tsx`
- `**/*.cs`
- `**/*.go`
- `**/*.c`
- `**/*.h`
- `**/*.cpp`
- `**/*.hpp`
- `**/*.php`
- `**/*.rb`
- `**/*.rs`
- `**/*.swift`

### Excluded files

- `**/node_modules/**`
- `**/vendor/**`
- `**/third_party/**`
- `**/generated/**`
- `**/dist/**`
- `**/*.min.js`

### Rule description

A `TODO`, `FIXME`, `HACK` or `XXX` comment that the change adds names a ticket (`PAY-123`, `#456`, a link to an
issue) or an owner (a person or team) who will follow it up, and says what is left to do.

Not findings: markers the change only moves or leaves unchanged; the words in ordinary prose (`nothing to do here`).

### Why we have the rule

A marker without a ticket or owner is a promise nobody holds. It stays in the code long after anyone remembers
what it meant, and the work it describes is never planned. A ticket or owner turns it into tracked work, and makes
it possible to find and remove the marker once the work is done.

### Examples: bad

```python
# TODO: handle partial refunds
def refund(payment):
    ...
```

```java
// FIXME
return rate;
```

### Examples: good

```python
# TODO(PAY-482): handle partial refunds; until then only full refunds are accepted.
def refund(payment):
    ...
```

```java
// FIXME(payments-team): the rate is cached for a day; refresh it when the bank publishes a new one.
return rate;
```
