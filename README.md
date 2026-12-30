# Sleep Number

NEW in 1.1: Now supports UD Mobile and Alexa direct alerts (requires the [Alexa Devices plugin](https://github.com/macjeff/alexa-devices-eisy)).

# Sleep Number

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

The plugin checks the bed every two minutes and the health numbers (sleep score, heart rate and so on) every 15 minutes. If SleepIQ has no score for the night yet, the last good score stays instead of dropping to 0. Restart the plugin after changing the email or password.

Third-party notices and license texts are in THIRD_PARTY_NOTICES.md. This plugin's own code is MIT licensed; see LICENSE.md.

## Phone alerts (UD Mobile)

Supports direct UD Mobile alerts, with no program to write: one sleep score a day for each side, bed commands not taking effect, the bed going offline, and the connection to SleepIQ being lost. Off until you turn them on.

1. On your phone, install the UD Mobile app, sign in to this eisy and allow notifications.
2. In this plugin's Configuration, add a custom parameter named `phone_alerts` with the value `yes`, and Save.
3. Optional: to alert one UD Mobile group only, add `alert_group` with the group's name exactly as UD Mobile shows it.
4. Optional: add `alert_skip` with the alerts you do not want, separated by commas: score, commands, connection, bed.
5. Score alerts: each side gets ONE sleep score alert a day, in the morning (8 AM to noon), and not again while the score keeps updating. To send the sides to different people, add `alert_groups` with the side name and group, for example `Sam=family`; `alert_group` is then used for everyone else.
6. Reload the eisy page, open the Sleep Number Controller node and press **Send Test Alert**.

## Alexa alerts

Supports Alexa alerts (requires the Alexa Devices plugin): your Echo or speaker group says the same alerts. Off until you turn them on.

1. Install **Alexa Devices**, version 2.2 or newer (2.1 works with Echo numbers only), from the eisy plugin store, and sign it in to Amazon. Page: https://github.com/macjeff/alexa-devices-eisy Forum: https://forum.universal-devices.com/topic/47873-alexa-devices-21-speaks-for-other-plugins/
2. In this plugin's Configuration, add `alexa_alerts` with the value `yes`, and Save.
3. Choose the Echo (optional): see **Pick which Echo speaks** below. Leave `alexa_device` empty and every Echo speaks.
4. Optional: `alexa_message` for your own wording, with {what} where the alert goes. Start it with `[announce]` for a chime.
5. Press **Send Test Alert**. The Echo says it within a few seconds.

- **alexa_device**: which Echo or speaker group speaks. Leave it empty and every Echo speaks. To use one, type its **name** (for example `Kitchen`) or its **number** (for example `5`). Capitals, spaces and apostrophes do not matter: `Jeffs office` finds Jeff's office. Names need Alexa Devices 2.2 or newer. See "Pick which Echo speaks" below for how to find the name and the number.

### Pick which Echo speaks

By default every Echo speaks. To use just one:

1. In eisy-ui, open the **Alexa Devices** plugin and click its **Announcements** node.
2. Press **Set Target**. The list shows every Echo and speaker group with its number, like **Kitchen (5)** or **Jeffs office (11)**. Do not choose one; just read it and close the list.
3. Open this plugin's **Configuration** page, add the setting **alexa_device**, and type the name (`Kitchen`) or the number (`5`). Press **Save**.
4. Press **Send Test Alert** on this plugin's controller node and listen. The Echo you picked should speak.

Good to know:
- A name or a number both work. Names are easier to read; numbers are shorter.
- If two Echos have similar names, type the whole name. A name that fits two Echos is refused, and the log says so.
- If the name matches no Echo, nothing is spoken and the log says "no Echo called ...". Check the spelling against the Set Target list.
- Speaker groups work too, so one group can reach many Echos.
- If you ever delete and reinstall Alexa Devices, names keep working, but numbers might change. Check the Set Target list again.
- To pick the Echo for one message only, start `alexa_message` with `[device Kitchen]` or `[device 5]`. Start it with `[announce]` for the announcement chime. You can use both: `[device Kitchen] [announce] Heads up. {what}`.

`alert_skip` applies to both. Alerts are checked once a minute, starting a few minutes after the plugin starts. They are extra notice only.

## Plugin notices

The messages this plugin shows on its own page about a problem (a failed sign-in, a lost connection and the like) can also alert you. Each is a separate setting, off until you add it: add a custom parameter named `Alert on plugin problem to UD Mobile` with the value `yes`, and/or one named `Alert on plugin problem to Alexa` with the value `yes`, then Save. Optional: `notice_group` sends the UD Mobile ones to another group than `alert_group`. Each problem is sent once, when it first appears. Alexa speaks on the Echo or speaker group set in `alexa_device` (empty or 0 is All Devices) and needs the Alexa Devices plugin.

## Settings (configuration page)

**Read first:** this is an unofficial interface to the SleepIQ cloud and may stop working if Sleep Number changes it. The head and foot commands move the bed. The health numbers are personal data.

Enter these two values and restart the plugin:

- **email**: the email address of your SleepIQ (Sleep Number app) account.
- **password**: that account's password.

The plugin signs in to the SleepIQ cloud with them. Only you should type them in; they are stored in the plugin's own settings on your eisy. The side nodes are named after the sleepers in the SleepIQ app, so there are no other settings.

**Tip:** the Status of the Sleep Number controller node shows Connected or Not Connected. It turns Not Connected at once if the first sign-in after a start fails, and after 30 minutes without a successful check. Make a program on it to send yourself a notification. A separate notice appears if a head/foot move reports success but the position never actually changes (SleepIQ accepted the command without the bed really moving) -- that means restart the plugin.
