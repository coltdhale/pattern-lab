"""Set a resource price from practice observations without reading their grades."""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
from random import Random
import sqlite3

from pattern_lab.offers import FIELDS, OfferLearner, priced_value, validate
from .budget_practice import BATCHES


def spend(menus,price):
    def choice(row):
        estimate,cost,work = row
        return priced_value(estimate,cost,price),-work
    return sum(max(menu,key=choice)[2] for menu in menus)


def find_price(menus,budget):
    """Each menu has one capacity, so cost and work have the same ordering."""
    if not menus or budget<0:
        raise ValueError('Missing menus or invalid budget')
    if spend(menus,0.)<=budget:
        return 0.
    lo,hi = 0.,32.
    if spend(menus,hi)>budget:
        raise ValueError('No feasible charge for the requested budget')
    for _ in range(18):
        mid = (lo+hi)/2
        if spend(menus,mid)<=budget:
            hi = mid
        else:
            lo = mid
    return hi


def forecasts(profile,menus):
    with closing(sqlite3.connect(':memory:')) as db:
        subject = OfferLearner(db)
        subject.install(profile)
        rng = Random(24616)
        for menu in menus:
            offers = dict(enumerate(menu))
            plan = {i:{} for i in offers}
            subject.choose(offers,plan,rng)
            yield [(plan[i]['offer']['estimate'],x[FIELDS.index('cost')],w)
                   for i,(w,x) in offers.items()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('anchor',type=Path)
    parser.add_argument('challenger',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    anchor = json.loads(args.anchor.read_text())
    challenger = json.loads(args.challenger.read_text())
    with gzip.open(args.folder/f'budget-{BATCHES[-1]}.json.gz','rt') as f:
        menus = [menu for menu,_,_ in json.load(f)]
    budget = spend(forecasts(anchor,menus),0.)
    rows = list(forecasts(challenger,menus))
    price = find_price(rows,budget)
    challenger['budget']['price'] = price
    validate(challenger)
    with args.output.open('x') as f:
        json.dump(challenger,f,allow_nan=False,separators=(',',':'))
        f.write('\n')
    print(json.dumps(dict(menus=len(rows),budget=budget,before=spend(rows,0.),
                          price=price,after=spend(rows,price))))


if __name__=='__main__':
    main()
