# War Bot Message Markup

War Bot Messages uses a custom markup syntax to format messages. This allows different clients to interpret and render messages according to their own design.

## Supported Tags

| Syntax | Description |
|---|---|
| `<b></b>` | Bold |
| `<i></i>` | Italic |
| `<u></u>` | Underline |
| `<c></c>` | Code |
| `<h1></h1>` | Large heading |
| `<h2></h2>` | Medium heading |
| `<h3></h3>` | Small heading |
| `<m></m>` | Mini text |
| `<f=EG>` | Flag (country code specified after `=`) |

## Examples

```text
<b>Important announcement!</b>
<i>Italic text</i>
<c>Code example</c>
<h2>War Declaration</h2>
<f=FR> France has declared war!
```

Tags can be nested to combine formatting where appropriate.