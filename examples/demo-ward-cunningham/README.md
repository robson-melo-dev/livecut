# Demo: "Ward Cunningham, Inventor of the Wiki"

The edit scripts used to make the README demo. Reproduce it:

```bash
curl -L -A "livecut-demo" -o ward.webm "https://upload.wikimedia.org/wikipedia/commons/transcoded/3/31/Ward_Cunningham%2C_Inventor_of_the_Wiki.webm/Ward_Cunningham%2C_Inventor_of_the_Wiki.webm.1080p.vp9.webm"
livecut -p ward init ward.webm --names "Ward Cunningham, wiki, WikiWikiWeb, Wikipedia"
cp examples/demo-ward-cunningham/*.json ward/edits/
livecut -p ward render
```

Source video: ["Ward Cunningham, Inventor of the Wiki"](https://commons.wikimedia.org/wiki/File:Ward_Cunningham,_Inventor_of_the_Wiki.webm) by Vgrigas, licensed [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Anything you make from it must keep the attribution and the same license.
