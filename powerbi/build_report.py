"""Regenerate the three Power BI report pages with native visuals."""

from pathlib import Path
import json
import hashlib

repo = Path(__file__).resolve().parents[1]
base = repo / "powerbi"
report = base / "Retention.Report"
defs = report / "definition"
sch = "https://developer.microsoft.com/json-schemas/fabric/"


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def schema(kind, ver="1.0.0"):
    return sch + "item/report/definition/" + kind + "/" + ver + "/schema.json"


def key(txt):
    return hashlib.sha1(txt.encode()).hexdigest()[:20]


write(
    base / "Retention.pbip",
    {
        "$schema": sch + "pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": "Retention.Report"}}],
        "settings": {"enableAutoRecovery": True},
    },
)
write(
    report / "definition.pbir",
    {
        "$schema": sch + "item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": "../Retention.SemanticModel"}},
    },
)
write(
    base / "Retention.SemanticModel" / "definition.pbism",
    {
        "$schema": sch + "item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "1.0",
        "settings": {},
    },
)
write(defs / "version.json", {"$schema": schema("versionMetadata"), "version": "2.0.0"})
ink = "#1B2543"
teal = "#3669C4"
pale = "#F1F3F9"
hot = "#BC542D"
gray = "#495271"
white = "#FFFFFF"
gold = "#CCA13F"
theme = {
    "name": "Orchard",
    "dataColors": [teal, hot, "#456690", gold, "#79B9AE", "#77476D", ink],
    "good": teal,
    "bad": hot,
    "neutral": gold,
    "foreground": ink,
    "background": white,
    "tableAccent": teal,
}
write(report / "StaticResources" / "RegisteredResources" / "Orchard.json", theme)
write(
    defs / "report.json",
    {
        "$schema": schema("report", "2.1.0"),
        "themeCollection": {
            "baseTheme": {
                "name": "CY24SU10",
                "reportVersionAtImport": "5.59",
                "type": "SharedResources",
            },
            "customTheme": {
                "name": "Orchard.json",
                "reportVersionAtImport": "5.59",
                "type": "RegisteredResources",
            },
        },
        "resourcePackages": [
            {
                "name": "SharedResources",
                "type": "SharedResources",
                "items": [
                    {"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}
                ],
            },
            {
                "name": "RegisteredResources",
                "type": "RegisteredResources",
                "items": [{"name": "Orchard.json", "path": "Orchard.json", "type": "CustomTheme"}],
            },
        ],
        "settings": {
            "useStylableVisualContainerHeader": True,
            "allowChangeFilterTypes": True,
            "useEnhancedTooltips": True,
            "useDefaultAggregateDisplayName": True,
            "filterPaneHiddenInEditMode": True,
        },
    },
)
pages = ["Revenue", "Cohort retention", "Inactivity risk"]
write(
    defs / "pages/pages.json",
    {
        "$schema": schema("pagesMetadata"),
        "pageOrder": list(map(key, pages)),
        "activePageName": key(pages[0]),
    },
)


def lit(t):
    if isinstance(t, bool):
        v = "true" if t else "false"
    elif isinstance(t, (float, int)):
        v = str(t) + "D"
    else:
        v = "'" + str(t).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": v}}}


def clr(t):
    return {"solid": {"color": lit(t)}}


def props(**obj):
    return [{"properties": obj}]


def bg(c):
    return props(show=lit(True), color=clr(c), transparency=lit(0))


def obj(title=None, col=white, fs=13):
    o = {
        "background": bg(col),
        "border": props(show=lit(False)),
        "dropShadow": props(show=lit(False)),
    }
    if title:
        o["title"] = props(
            show=lit(True),
            text=lit(title),
            fontColor=clr(ink),
            fontSize=lit(fs),
            bold=lit(True),
            alignment=lit("left"),
            fontFamily=lit("Segoe UI Semibold"),
        )
    return o


def fields(table, names):
    global dim, current
    current = table
    dim = {k: table for k in names}


def field(n):
    return {
        "Column" if n in dim else "Measure": {
            "Expression": {"SourceRef": {"Entity": dim.get(n, current)}},
            "Property": n,
        }
    }


def proj(n, active=False):
    v = {"field": field(n), "queryRef": dim.get(n, current) + "." + n, "nativeQueryRef": n}
    if active:
        v["active"] = True
    return v


def query(state, sort=None):
    q = {
        "queryState": {
            k: {"projections": [proj(x, k in ["Category", "Series"]) for x in names]}
            for k, names in state.items()
        }
    }
    if sort:
        q["sortDefinition"] = {"sort": [{"field": field(sort[0]), "direction": sort[1]}]}
    return q


class Page:
    def __init__(self, n):
        self.n = n
        self.vis = 0
        self.path = defs / "pages" / key(pages[n])
        write(
            self.path / "page.json",
            {
                "$schema": schema("page", "2.0.0"),
                "displayName": pages[n],
                "name": key(pages[n]),
                "displayOption": "FitToPage",
                "height": 720,
                "width": 1280,
                "objects": {"background": props(color=clr(pale), transparency=lit(0))},
            },
        )

    def visual(self, id, kind, x, y, w, h, ct, q=None, objects=None):
        vn = key(str(self.n) + "_" + id)
        v = {"visualType": kind, "visualContainerObjects": ct, "drillFilterOtherVisuals": True}
        if q:
            v["query"] = q
        if objects:
            v["objects"] = objects
        self.vis += 1
        j = {
            "$schema": schema("visualContainer", "2.1.0"),
            "name": vn,
            "position": {
                "x": x,
                "y": y,
                "height": h,
                "width": w,
                "z": self.vis * 1000,
                "tabOrder": self.vis * 1000,
            },
            "visual": v,
        }
        write(self.path / "visuals" / vn / "visual.json", j)

    def text(self, id, x, y, w, h, lines, background):
        ct = obj(None, background)
        ct["visualHeader"] = props(show=lit(False))
        paragraphs = []
        for text, c, s, b in lines:
            paragraphs.append(
                {
                    "textRuns": [
                        {
                            "value": text,
                            "textStyle": {
                                "fontFamily": "Segoe UI",
                                "fontWeight": "bold" if b else "normal",
                                "fontSize": str(s) + "pt",
                                "color": c,
                            },
                        }
                    ]
                }
            )
        self.visual(
            id, "textbox", x, y, w, h, ct, objects={"general": props(paragraphs=paragraphs)}
        )

    def top(self, title, filters):
        self.text(
            "title",
            16,
            14,
            622,
            79,
            [
                ("   RETAIL     /     UCI ONLINE RETAIL II     /     GBP", "#B8CDFF", 10, True),
                ("  " + title, white, 21, True),
            ],
            ink,
        )
        for i, fieldname in enumerate(filters):
            self.visual(
                "filter" + fieldname,
                "slicer",
                650 + i * 208,
                14,
                198,
                79,
                obj(),
                query({"Values": [fieldname]}),
                {
                    "data": props(mode=lit("Dropdown")),
                    "header": props(show=lit(True), fontColor=clr(ink), textSize=lit(11)),
                    "items": props(fontColor=clr(ink), textSize=lit(11)),
                    "selection": props(selectAllCheckboxEnabled=lit(True), singleSelect=lit(False)),
                },
            )

    def kpis(self, pairs):
        for i, (m, t, c, prec) in enumerate(pairs):
            ct = obj(t, white, 12)
            ct["title"][0]["properties"]["alignment"] = lit("center")
            ct["title"][0]["properties"]["fontColor"] = clr(gray)
            self.visual(
                "kpi" + m,
                "card",
                16 + 315 * i,
                105,
                303,
                91,
                ct,
                query({"Values": [m]}),
                {
                    "categoryLabels": props(show=lit(False)),
                    "labels": props(
                        color=clr(c),
                        labelDisplayUnits=lit(1),
                        labelPrecision=lit(prec),
                        fontSize=lit(24),
                        fontFamily=lit("Segoe UI Semibold"),
                    ),
                },
            )

    def chart(self, name, kind, box, title, cat, vals, series=None, sort=None, tooltips=None):
        oa = {
            "categoryAxis": props(
                show=lit(True), showAxisTitle=lit(False), labelColor=clr(gray), fontSize=lit(10)
            ),
            "valueAxis": props(
                show=lit(True),
                showAxisTitle=lit(False),
                labelColor=clr(gray),
                fontSize=lit(10),
                gridlineColor=clr("#E4EBEB"),
            ),
            "legend": props(
                show=lit(bool(series) or len(vals) > 1),
                showTitle=lit(False),
                position=lit("Top"),
                labelColor=clr(gray),
                fontSize=lit(10),
            ),
        }
        state = {"Category": [cat], "Y": vals}
        if series:
            state["Series"] = [series]
        if tooltips:
            state["Tooltips"] = tooltips
        if kind == "lineChart":
            oa["lineStyles"] = props(strokeWidth=lit(3), showMarker=lit(True), markerSize=lit(6))
        self.visual(name, kind, *box, obj(title), query(state, sort), oa)

    def table(self, box, title, names, sort):
        oa = {
            "grid": props(
                gridVertical=lit(False),
                gridHorizontal=lit(True),
                gridHorizontalColor=clr("#E5ECEC"),
                rowPadding=lit(4),
                textSize=lit(11),
            ),
            "columnHeaders": props(
                fontColor=clr(gray),
                backColor=clr(white),
                fontFamily=lit("Segoe UI Semibold"),
                fontSize=lit(11),
            ),
            "values": props(
                fontColorPrimary=clr(ink),
                backColorPrimary=clr(white),
                backColorSecondary=clr("#F4F8F8"),
                fontSize=lit(11),
            ),
            "total": props(
                totals=lit(True), fontColor=clr(ink), backColor=clr("#E5EBFB"), fontSize=lit(11)
            ),
        }
        self.visual("table", "tableEx", *box, obj(title), query({"Values": names}, sort), oa)

    def foot(self, s):
        self.text("foot", 16, 675, 1248, 34, [(s, gray, 11, False)], pale)


fields("Sales", ["Month", "Quarter", "Year", "Market"])
page = Page(0)
page.top("Customer revenue", ["Market", "Year", "Quarter"])
page.kpis(
    [
        ("Net sales", "Net merchandise sales", ink, 0),
        ("Orders", "Orders", ink, 0),
        ("Avg order", "Average order", teal, 0),
        ("Credit share", "Credits / gross sales", hot, 1),
    ]
)
page.chart(
    "money",
    "lineChart",
    (16, 208, 686, 265),
    "Monthly net sales  ·  GBP",
    "Month",
    ["Net sales"],
    sort=("Month", "Ascending"),
    tooltips=["Gross sales", "Credits", "Orders"],
)
page.chart(
    "orders",
    "clusteredColumnChart",
    (714, 208, 550, 265),
    "Purchase volume by month",
    "Month",
    ["Orders"],
    sort=("Month", "Ascending"),
    tooltips=["Avg order", "Credit share"],
)
page.table(
    (16, 485, 1248, 183),
    "Quarterly mix across selected years",
    ["Quarter", "Orders", "Gross sales", "Credits", "Credit share", "Net sales", "Avg order"],
    ("Quarter", "Ascending"),
)
page.foot(
    "Dec 2009 – Nov 2011   /   Identified customers only. Credits use the date posted. Select a month to explore its contribution."
)
fields("Cohorts", ["Cohort", "Market", "Start year", "Start quarter", "Age"])
page = Page(1)
page.top("Cohort retention", ["Market", "Start year", "Start quarter"])
page.kpis(
    [
        ("Cohort size", "First observed buyers", ink, 0),
        ("Month 1", "Month 1 repeat rate", teal, 1),
        ("Month 3", "Month 3 repeat rate", ink, 1),
        ("Month 6", "Month 6 repeat rate", ink, 1),
    ]
)
page.chart(
    "curve",
    "lineChart",
    (16, 208, 590, 258),
    "Repeat purchase rate by months since first order",
    "Age",
    ["Retention"],
    sort=("Age", "Ascending"),
)
page.chart(
    "cohorts",
    "clusteredColumnChart",
    (618, 208, 646, 258),
    "Month 3 repeat rate by first purchase month",
    "Cohort",
    ["Month 3"],
    sort=("Cohort", "Ascending"),
    tooltips=["Cohort size"],
)
page.table(
    (16, 478, 1248, 190),
    "Repeat purchases by first observed month",
    ["Cohort", "Cohort size", "Month 1", "Month 3", "Month 6", "Month 9", "Month 12"],
    ("Cohort", "Ascending"),
)
page.foot(
    "Month 0 is the first observed order. Each rate uses only cohorts old enough to be observed. A blank means the month falls outside the data."
)
fields("Buyers", ["Market", "Segment", "Priority", "Risk band", "Recency band", "Account"])
page = Page(2)
page.top("Customer inactivity risk", ["Market", "Segment", "Priority"])
page.kpis(
    [
        ("Buyers scored", "Buyers scored", ink, 0),
        ("Inactive", "No repeat order", ink, 0),
        ("Inactivity rate", "90-day inactivity", hot, 1),
        ("Inactive spend", "Prior spend of inactive buyers", teal, 0),
    ]
)
page.chart(
    "calibration",
    "clusteredColumnChart",
    (16, 208, 585, 230),
    "Predicted and observed inactivity by risk band",
    "Risk band",
    ["Mean risk", "Inactivity rate"],
    sort=("Risk band", "Ascending"),
    tooltips=["Buyers scored"],
)
page.chart(
    "segment",
    "barChart",
    (613, 208, 651, 230),
    "Prior spend of inactive buyers by segment  ·  GBP",
    "Segment",
    ["Inactive spend"],
    sort=("Inactive spend", "Descending"),
    tooltips=["Inactive", "Buyers scored"],
)
page.table(
    (16, 450, 1248, 218),
    "September 2011 holdout  ·  last 180 days vs. next 90 days",
    [
        "Segment",
        "Buyers scored",
        "Inactive",
        "Inactivity rate",
        "Mean risk",
        "Prior spend",
        "Inactive spend",
        "Next spend",
    ],
    ("Buyers scored", "Descending"),
)
page.foot(
    "Top 250 uses the balanced ranking. Inactive spend is past sales from buyers who placed no order in the next 90 days. It measures historical value."
)
