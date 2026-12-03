# Bug hunt: example run

Member bookings in the web portal

- Date: 2026-12-03
- Stack: Example only: standing local run against the local test database
- backend: `0000000000000000000000000000000000000000`
- portal: `1111111111111111111111111111111111111111`

## Summary

| Severity | Bugs |
| --- | --- |
| Blocker | 0 |
| Major | 1 |
| Minor | 0 |
| Cosmetic | 1 |
| Total | 2 |

| ID | Severity | Title | Area | Status |
| --- | --- | --- | --- | --- |
| [BUG-001](#bug-001) | major | Cancelled booking still shows as booked in My bookings | member-bookings | Confirmed |
| [BUG-002](#bug-002) | cosmetic | Booking date picker label cut off on narrow screens | member-bookings | Confirmed |

## BUG-001: Cancelled booking still shows as booked in My bookings

**Severity:** major · **Status:** Confirmed

- Area: member-bookings
- Surface: portal
- Role: member
- Where: My bookings (/bookings)
- Frequency: 2 of 2 tries; reproduced by a second tester

### Effect on users now

A member who cancels a court still sees it as booked, so they think the cancel failed and try again or turn up for a court they gave away. Every member who cancels hits this until they reload the page.

### Before you start

Signed in with the member test login; one future court booking exists.

### Steps

1. Open My bookings
2. Press Cancel on the booking
3. Confirm with Yes, cancel

### Expected

The booking leaves the list or shows Cancelled. (source: Feature map entry bookings, step 4)

### Actual

Toast says "Booking cancelled" but the row still shows "Booked" until the page is reloaded.

### Screenshots

![Row still says Booked after the toast](shots/member-bookings-01-after-cancel.png)

*Row still says Booked after the toast*

### Other evidence

- The bookings list from the API, read after the cancel, shows the booking as cancelled

## BUG-002: Booking date picker label cut off on narrow screens

**Severity:** cosmetic · **Status:** Confirmed

- Area: member-bookings
- Surface: portal
- Role: member
- Where: Book a court (/book)
- Frequency: 2 of 2 tries

### Effect on users now

On a phone-sized window the date label reads "Choose da", which looks unfinished but does not stop anyone booking.

### Steps

1. Narrow the window to 375 px
2. Open Book a court

### Expected

The full label "Choose date" is visible. (source: plain sense)

### Actual

The label shows "Choose da".

### Screenshots

![Label cut off at 375 px](shots/member-bookings-02-label.png)

*Label cut off at 375 px*

## Coverage

| Area | Surface | Role | Status | Notes |
| --- | --- | --- | --- | --- |
| member-bookings | portal | member | covered | All journeys driven |
| card-payments | portal | member | unreachable | Payment target not running on this stack |
