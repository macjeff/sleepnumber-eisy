# Sleep Number for eisy

**Put your Sleep Number bed to work in your eisy.**

- Know who is in bed, so programs can lock up, dim the lights or set the heat
- Read and set each side's Sleep Number
- Move head and foot, or go to Favorite, Read, Watch TV, Flat and Zero G
- Snore and Partner Snore: raise a head a little, then it comes back down after an hour
- See the overnight numbers: sleep score, heart rate, breathing rate and HRV
- Sides are named after the sleepers in your SleepIQ app
- Get told if the connection is lost or a command is not taking effect

**Examples:**

- A "Time for Bed" program puts the bed flat and turns off the TV
- A daily program emails you your sleep report: score, heart rate, breathing rate and HRV

![A Sleep Number side node with example numbers](sleep_number_side.png)

**Price:** 7-day free trial, then $15. In eisy-ui open Plugins, add a Store plugin, and pick **Sleep Number** (author macjeff).

## Details

Connects a Sleep Number (SleepIQ) bed to the eisy through the SleepIQ cloud. It needs internet and your SleepIQ account; there is no local connection to the bed.

**Warning, please read:** this is an unofficial interface to the SleepIQ cloud. It is not made or supported by Sleep Number, and Sleep Number can change it at any time. The head and foot commands physically move the bed, so be careful what you automate while someone is in it. The overnight health numbers (sleep score, heart rate, breathing rate, HRV) are personal health data: they appear on the node pages and in anything that reads the eisy, so think about who can see them.

**Setup**
1. Install the plugin and open its configuration page.
2. Enter the email and password of your SleepIQ (Sleep Number app) account. Type them in yourself; they are stored in the plugin's own settings on your eisy.
3. Restart the plugin. The nodes appear after the first check.

**Nodes**
- **The controller node** shows the connection **Status**: Connected, or Not Connected. See "Knowing when it is down" below. It also has a **Restart Plugin** command, so a program (or UD Mobile) can restart the plugin.
- **One node per sleeper side,** named after the sleeper in the SleepIQ app (for example "Alex Side"): Occupancy (Occupied or Not Occupied), Sleep Number (read and set), head position (read and set), pressure, the base position preset, and the overnight health numbers. Health numbers show N/A until the bed reports them.
- **One bed node:** Online or Offline, and foot position (read and set).

**Knowing when it is down:** the plugin checks the bed every two minutes. If the first sign-in or check after a start fails (wrong password, bed powered off, no internet), the controller Status turns Not Connected right away and the notice "Sleep Number: connection lost, restart plugin" appears on the plugin page. If it was working and then no check succeeds for 30 minutes, the Status turns Not Connected and the notice appears. It turns Connected again, and the notice goes away, with the next successful check. If you clear the notice, it stays cleared while that same problem continues. Make a program on the controller Status to send yourself a notification.

**Self-healing:** SleepIQ sometimes answers a sign-in without the adjustable base, which would leave every head, foot and preset command refused. When that happens the plugin signs in again by itself and sends the same command again, and a routine check that finds the base missing signs in again on the next check. If the base is still missing after the retries, or for three checks in a row, the controller's **Commands Not Taking Effect** turns Yes. Make a program on it to send yourself a notification.

**Which side is which:** left and right are your own left and right as you lie in the bed (swapped if you stood at the foot of the bed facing the pillows). The side nodes take their names from the sleepers in the SleepIQ app, so you do not need to enter any names.

**Commands (side node):** Set Sleep Number (multiples of 5), Set Head Position, Head Flat, Go To Preset, and one command for each preset (Favorite, Read, Watch TV, Flat, Zero G), Snore (raises this side's head a little, then returns it after an hour), Partner Snore (does the same for the other side), the matching end commands, and Stop Movement. **Bed node:** Set Foot Position and Foot Flat.

**How movement is handled:** the bed base can only move one side at a time, and it moves a long distance in bursts: it stops by itself every half a minute or so, so a big move needs the same command again several times. The bed's position reading also comes late, so the plugin does not wait for a stop to show up in it. A head or foot command is sent, sent a second time about two and a half seconds later to wake an idle base, then sent again every five seconds (up to sixteen times) until the position reading reaches the target. The plugin reads the position about every two seconds, returns only when the move is done (or after two and a half minutes), and only then starts the next command, for the other side. A move within three percent of its target counts as arrived. The SleepIQ cloud sometimes times out, so a command that arrives while the plugin is signed out signs in first, and a failed command is tried once more.

The plugin checks the bed every two minutes and the health numbers about once an hour. Restart the plugin after changing the email or password.

Third-party notices and license texts are in THIRD_PARTY_NOTICES.md. This plugin's own code is MIT licensed; see LICENSE.md.

## Settings (configuration page)

**Read first:** this is an unofficial interface to the SleepIQ cloud and may stop working if Sleep Number changes it. The head and foot commands move the bed. The health numbers are personal data.

Enter these two values and restart the plugin:

- **email**: the email address of your SleepIQ (Sleep Number app) account.
- **password**: that account's password.

The plugin signs in to the SleepIQ cloud with them. Only you should type them in; they are stored in the plugin's own settings on your eisy. The side nodes are named after the sleepers in the SleepIQ app, so there are no other settings.

**Tip:** the Status of the Sleep Number controller node shows Connected or Not Connected. It turns Not Connected at once if the first sign-in after a start fails, and after 30 minutes without a successful check. Make a program on it to send yourself a notification. A separate notice appears if a head/foot move reports success but the position never actually changes (SleepIQ accepted the command without the bed really moving) -- that means restart the plugin.

## Changelog

### 1.0.0 - 2026-12
- First release.

FULLY COMPATIBLE WITH NEW EISY PLUGINS.
