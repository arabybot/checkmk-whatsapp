Sends host and service notifications to WhatsApp from your own business number, through ArabyBot and the official WhatsApp Business API.

## What it does

- Problems, recoveries, acknowledgements, downtimes, flapping and custom notifications.
- Bulk notifications: many events arrive as one message.
- No alert twice: every notification carries its own reference, and a repeated send is recognised.
- A failed send is reported to Checkmk with the reason, so it shows in the history.

## Requirements

- Checkmk 2.3, 2.4 or 2.5. Every change is tested on a running site of each.
- An ArabyBot account with a connected WhatsApp number and a send key. ArabyBot is a paid service, and Meta charges template messages by the recipient's country.
- An approved WhatsApp template in the utility category with two variables: the title and the details.
- The site must be able to open https://app.arabybot.com

## Setup

1. Install and enable the package.
2. Write each person's phone in **Pager address** of their user, with the country code.
3. Add a notification rule with the method **WhatsApp (ArabyBot)** and these parameters, one in each line: key=abk_..., template=server_alert, language=en

The full guide in English, Arabic and French: https://arabybot.com/integrations/checkmk?lang=en

Source and tests: https://github.com/arabybot/checkmk-whatsapp

License: GPL v2
