#!/usr/bin/env python3
"""Build a presentation-only overlay from the currently installed native app."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
PREFIX = "/org/gnome/Software/"
BINARY = Path("/usr/bin/gnome-software")
TARGETS = {
    "gs-shell.ui": ("GsShell", "sl-store"),
    "gs-overview-page.ui": ("GsOverviewPage", "sl-explore"),
    "gs-category-page.ui": ("GsCategoryPage", "sl-explore"),
    "gs-summary-tile.ui": ("GsSummaryTile", "sl-app-card"),
    "gs-category-tile.ui": ("GsCategoryTile", "sl-category"),
    "gs-feature-tile.ui": ("GsFeatureTile", "sl-feature"),
    "gs-details-page.ui": ("GsDetailsPage", "sl-details"),
    "gs-installed-page.ui": ("GsInstalledPage", "sl-list-page"),
    "gs-search-page.ui": ("GsSearchPage", "sl-list-page"),
    "gs-updates-page.ui": ("GsUpdatesPage", "sl-list-page"),
}
REQUIRED = {"gs-shell.ui", "gs-overview-page.ui", "style.css"}

def command(*args):
    env = dict(os.environ)
    env.pop("G_RESOURCE_OVERLAYS", None)
    return subprocess.check_output(args, stderr=subprocess.PIPE, env=env)

def resources():
    candidates = [BINARY]
    try:
        for line in command("pacman", "-Qlq", "gnome-software").decode().splitlines():
            p = Path(line)
            if p.is_file() and (p.suffix == ".gresource" or
                (str(p).startswith("/usr/lib/gnome-software/") and
                 "/plugins-" not in str(p) and ".so" in p.name)):
                candidates.append(p)
    except (OSError, subprocess.CalledProcessError):
        pass
    found = {}
    seen = set()
    for p in candidates:
        if not p.is_file() or p.resolve() in seen:
            continue
        seen.add(p.resolve())
        try:
            for name in command("gresource", "list", str(p)).decode().splitlines():
                if name.startswith(PREFIX):
                    short = name[len(PREFIX):]
                    if short in TARGETS or short == "style.css":
                        found.setdefault(short, (p,name))
        except (OSError, subprocess.CalledProcessError):
            continue
        if set(TARGETS) | {"style.css"} <= found.keys():
            break
    if not REQUIRED <= found.keys():
        raise ValueError("Missing resources: " + ", ".join(sorted(REQUIRED-found.keys())))
    return found

def prop(node, name):
    normalized = name.replace("_","-")
    return next((p for p in node.findall("property")
                 if p.get("name","").replace("_","-")==normalized),None)

def number(node, name):
    p=prop(node,name)
    if p is not None and not any(k.startswith("bind-") for k in p.attrib):
        try: return int(p.text.strip())
        except (ValueError, AttributeError): pass
    return None

def set_number(node, name, value, existing_only=True):
    p=prop(node,name)
    if p is not None:
        if number(node,name) is None: return False
        if number(node,name)==value: return False
    elif existing_only:
        return False
    else:
        p=ET.Element("property",{"name":name})
        # These properties must precede the widget's children.
        idx=next((i for i,e in enumerate(node) if e.tag!="property"),len(node))
        node.insert(idx,p)
    p.text=str(value)
    return True

def add_class(node, cls):
    s=node.find("style")
    if s is None:
        s=ET.SubElement(node,"style")
    if not any(c.get("name")==cls for c in s.findall("class")):
        ET.SubElement(s,"class",{"name":cls})

def patch_xml(data, filename):
    expected, cls = TARGETS[filename]
    # Data is extracted freshly from the installed distribution, not downloaded.
    root=ET.fromstring(data.rstrip(b"\0"))
    template=root.find("template")
    if template is None or template.get("class")!=expected:
        raise ValueError("Unexpected template identity in "+filename)
    add_class(template,cls)
    changes=0
    if filename=="gs-shell.ui":
        for name, value in (("default-width",1280),("default-height",800)):
            changes += set_number(template,name,value)
    if filename in {"gs-overview-page.ui","gs-category-page.ui","gs-details-page.ui"}:
        for obj in template.iter("object"):
            kind=obj.get("class")
            if kind=="AdwClamp":
                maximum=number(obj,"maximum-size")
                if maximum is not None and 750 <= maximum <= 1100:
                    changes += set_number(obj,"maximum-size", 
                                          1120 if filename=="gs-details-page.ui" else 1240)
            if kind=="GtkFlowBox" and filename!="gs-details-page.ui":
                ident=obj.get("id","")
                for name in ("row-spacing","column-spacing"):
                    changes += set_number(obj,name,12)
                if ident=="flowbox_categories":
                    add_class(obj,"sl-category-list")
                    minimum=number(obj,"min-children-per-line") or 1
                    if minimum<=6:
                        changes+=set_number(obj,"max-children-per-line",6,False)
                    changes+=set_number(obj,"margin-top",4)
                    changes+=set_number(obj,"margin-bottom",12)
                elif ident in {"box_curated","box_recent","box_all_apps","box_popular",
                              "box_deployment_featured"}:
                    minimum=number(obj,"min-children-per-line") or 1
                    if minimum<=4:
                        changes+=set_number(obj,"max-children-per-line",4,False)
            if filename=="gs-overview-page.ui" and kind=="GsFeaturedCarousel":
                height=number(obj,"height-request")
                if height is not None and height>=280:
                    changes+=set_number(obj,"height-request",260)
            if (filename=="gs-overview-page.ui" and kind=="GtkLabel" and
                obj.get("id","").endswith("_heading")):
                changes+=set_number(obj,"margin-top",22)
                changes+=set_number(obj,"margin-bottom",10)
        if filename=="gs-overview-page.ui":
            # Reorder only direct sibling widgets in their original GtkBox.
            # Never move children across parents or change IDs, class, signals,
            # bindings, action names, or any runtime visibility.
            for box in template.iter("object"):
                if box.get("class")!="GtkBox":
                    continue
                children=box.findall("child")
                category=next((c for c in children if c.find("object[@id='flowbox_categories']") is not None),None)
                featured=next((c for c in children if c.find("object[@id='featured_carousel']") is not None),None)
                if category is not None and featured is not None:
                    if list(box).index(category)>list(box).index(featured):
                        box.remove(category)
                        box.insert(list(box).index(featured),category)
                        changes+=1
                    break
    return ET.tostring(root, encoding="utf-8", xml_declaration=True),changes

def build(root=ROOT, found=None):
    found = resources() if found is None else found
    stage = Path(tempfile.mkdtemp(prefix=".build-",dir=root))
    destination=root/"overlay"
    try:
        counts={}
        for filename,(container,name) in found.items():
            raw=command("gresource","extract",str(container),name)
            if filename=="style.css":
                result=raw.rstrip(b"\0")+b"\n\n"+(root/"store.css").read_bytes()+b"\n"
            else:
                try: result,counts[filename]=patch_xml(raw,filename)
                except (ET.ParseError,ValueError) as e:
                    if filename in REQUIRED: raise
                    print("Skipped optional resource:",filename,e,file=sys.stderr)
                    continue
            (stage/filename).write_bytes(result)
        if not REQUIRED <= {p.name for p in stage.iterdir()}:
            raise ValueError("Missing mandatory output resources")
        if destination.is_symlink():
            raise ValueError("Overlay output is unexpectedly a symlink")
        # Same filesystem rename; the app doesn't start until preparation ends.
        old=Path(tempfile.mkdtemp(prefix=".old-",dir=root))
        try:
            if destination.exists():
                os.replace(destination,old/"overlay")
            os.replace(stage,destination)
        except Exception:
            if old.joinpath("overlay").exists() and not destination.exists():
                os.replace(old/"overlay",destination)
            raise
        finally:
            shutil.rmtree(old)
        print("Lavender Store: %d interface resources + theme, %d layout changes." % (len(counts),sum(counts.values())))
        return counts
    finally:
        if stage.exists(): shutil.rmtree(stage)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--safe",action="store_true",help="Fall back to stock if rebuilding fails")
    opt=p.parse_args()
    try:
        build()
    except Exception as exc:
        print("Lavender Store: "+str(exc),file=sys.stderr)
        if opt.safe:
            dest=ROOT/"overlay"
            if dest.is_symlink(): dest.unlink()
            elif dest.is_dir(): shutil.rmtree(dest)
            # With no replacement files, GLib uses the original resources.
            print("Using original GNOME Software resources.",file=sys.stderr)
        else:
            sys.exit(1)
