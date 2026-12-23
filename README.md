# WhatsApp notifications for Checkmk

[![Tests](https://github.com/arabybot/checkmk-whatsapp/actions/workflows/tests.yml/badge.svg)](https://github.com/arabybot/checkmk-whatsapp/actions/workflows/tests.yml)

A notification method that sends Checkmk problems and recoveries to WhatsApp from your own business number. It goes through [ArabyBot](https://arabybot.com/integrations/checkmk?lang=en) and Meta's official WhatsApp Business API, so there is no phone to keep connected.

- Checkmk **2.3, 2.4 and 2.5**. Every change is tested on a running site of each version.
- **Bulk notifications**: many events arrive as one message.
- **No alert twice.** A send that fails for a moment is tried again, and ArabyBot recognises the same notification.
- One Python file and nothing to install beside it.

What arrives:

> Server alert: CRITICAL web1: Shop
> Details: CRIT - the shop does not answer; 2026-12-23 09:10:00

## Set it up

**1. In ArabyBot.** Connect your WhatsApp number, then create a send key under *Developer tools*. It starts with `abk_`. ArabyBot is a paid service; Meta charges template messages by the recipient's country.

**2. The template.** WhatsApp delivers a business message at any hour only when it uses a template Meta approved. Create one named `server_alert` in the *utility* category, with two variables:

> Server alert: {{1}}
> Details: {{2}}
> Sent by your monitoring system.

**3. Install the package.** Download `whatsapp_arabybot-….mkp` from the [Checkmk Exchange](https://exchange.checkmk.com/p/whatsapp-arabybot) or the [releases](https://github.com/arabybot/checkmk-whatsapp/releases/latest), then as the site user:

```
mkp add whatsapp_arabybot-1.0.0.mkp
mkp enable whatsapp_arabybot 1.0.0
```

The commercial editions can upload it under *Setup → Maintenance → Extension packages*. Without packages, copy `whatsapp_arabybot` to `~/local/share/check_mk/notifications/` and make it executable.

**4. The phones.** Write each person's phone in **Pager address** of their user, with the country code, such as `201001234567`.

**5. The rule.** Add a notification rule with the method **WhatsApp (ArabyBot)**, and one parameter in each line:

```
key=abk_…
template=server_alert
language=en
```

Then use *Fake check results* on a service, or send a custom notification, to see it arrive.

## Parameters

| Parameter | What it is |
|---|---|
| `key` | The ArabyBot send key. To keep it out of the rule, leave it out and write the key in `~/etc/arabybot.key`, readable by the site user only. |
| `template` | The name of the approved template. Without it a plain text goes out, which WhatsApp delivers only within 24 hours of that person's last message to your number. |
| `language` | The template's language, such as `en` or `ar`. The default is `en`. |
| `from` | The number to send from, when your account has more than one. |
| `to` | Phones to use in place of the contact's pager address, with commas between them. |

## When a message does not arrive

The reason is in the notification history of the service, and in `~/var/log/notify.log`:

| Reason | What to do |
|---|---|
| `INVALID_KEY` | The key is wrong or was revoked. |
| `no send key` | Add `key=…`, or write the key in the file. |
| `no phone` | Fill in the user's pager address. |
| `no answer from ArabyBot` | The site must be able to open `https://app.arabybot.com`. A proxy is read from `https_proxy` in the site's environment. |
| Another code | It is described in the [send API guide](https://arabybot.com/guides/whatsapp-send-api-reference?lang=en). |

A refused message is reported to Checkmk as final. After a moment's failure the script tries three times, and then leaves it to the notification spooler of the commercial editions.

## Files

`whatsapp_arabybot` is the script and `python3 mkp.py` builds the package. `tests/test_script.py` runs the script as Checkmk does, and `tests/e2e.py` installs the package on a real site, fails a service and checks what is sent.

Also from ArabyBot: alerts on WhatsApp from [Zabbix](https://github.com/arabybot/zabbix-whatsapp), from [Prometheus Alertmanager and Grafana](https://github.com/arabybot/arabybot-go#alerts-on-whatsapp), and from [CI pipelines](https://github.com/arabybot/ci-whatsapp).

<div dir="rtl">

## بالعربي

إضافة لنظام Checkmk ترسل تنبيهات السيرفرات على واتساب من رقم شركتك الرسمي عن طريق عربي بوت: المشكلة حين تبدأ، ورسالة حين تنتهي، ورسالة واحدة تجمع التنبيهات الكثيرة. تعمل مع الإصدارات 2.3 و2.4 و2.5.

الشرح بالعربي: https://arabybot.com/integrations/checkmk

</div>

## License

GPL v2, like Checkmk. Checkmk is a trademark of Checkmk GmbH, and this package is not made by them. Questions: support@arabybot.com
