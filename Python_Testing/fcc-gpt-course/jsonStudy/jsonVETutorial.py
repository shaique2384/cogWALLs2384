import json
from pprint import pprint

#catalog_str=
'''
{
    "products": [
        {
            "name": "Matcha",
            "price": 12.99,
            "in_stock": true,
            "sale_price": 8.99
        },
        {
            "name": "Black Tea",
            "price": 9.99,
            "in_stock": false,
            "sale_price": null
        }
    ]
}

'''

with open('catalog.json','r') as file:
    catalog=json.load(file)

# Running for loops will be buggy as the "Black Tea" will not be put on sale. So calling catalog['products'][1]['sale_price'] or running a loop will cause error as the dictionaries don't share the same structure. 
#pprint(catalog['products'],width=40)

#for product in catalog['products']:
    #print(product['sale_price'])
    # Providing a null with "sale_price" key in json solves the problem, it is python None equivalent to json.
    # Now Python prints <8.99 None>

# We can also use get() method of python dicts remember getkeys, getvalues?
#for product in catalog["products"]:
    #print(product.get("sale_price"))
    # It .get() method returns the values while ignoring error if looping over assymetric dictionaries.
    # It will return None even if we don't correct from the catalog.json file.

# Ro store multiple values under a single key we can use json array, just a list as a value of the key, for example let's add small, mediam and large "sizes" to our json.
#catalog_str=
'''
{
    "products": [
        {
            "name": "Matcha",
            "price": 12.99,
            "in_stock": true,
            "sale_price": 8.99,
            "sizes": [
                "small",
                "medium",
                "large"
            ]
        },
        {
            "name": "Black Tea",
            "price": 9.99,
            "in_stock": false,
            "sizes": [
                "small",
                "medium",
                "large"
            ]
        }
    ]
}

'''
# This assigning values using layers and layers upon dict(0 and list(0) is called nesting

catalog["products"][0].get("sizes").append("extra_large")
# Just a list append, but make sure to use double quotes!
with open('catalog.json','w') as file:
    json.dump(catalog,file,indent=2) # indent=2 is optional, for efficient compute we don't need indent, it's just human readability aid.
    # Catalogue is the dictionary we created inside current process using json.load(file) earlier in the code

