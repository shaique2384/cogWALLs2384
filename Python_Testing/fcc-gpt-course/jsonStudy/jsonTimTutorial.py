import json

json_string='''
    {
        "students":[
            {
                "id":1,
                "name":"Tim",
                "age":21,
                "full-time":true
            },
            {
                "id":2,
                "name":"Joe",
                "age":33,
                "full-time":false
            }
        ]
    }
'''
data=json.loads(json_string)
# .loads loads string and if formats allow it creates a dictionary out of it.
#print(data['students'][0]['full-time'])
# We can reassign and create new keys using the python dictionary.
data['test']=True
# To create a json we need to dumps or dump string so that it becomes another json dictinary with updated keys and values
'''In json we have to use single quotation mark and booleans are lowercased as opposed to Capitalized in python'''
new_json0=json.dumps(data)
# Again dumps meaning dump str
##pprint(new_json0,width=40)
new_json=json.dumps(data,indent=2,sort_keys=True) # sort_keys is self explanatory, and 2 wins between 4,2
'''Above is much better that pprint, but if we want to wordwrap our raw json pprint is a sweetheart'''
#print(new_json)

with open('jsonTimTutorial.json','r') as f:
    json_data=json.load(f)
    # This time json.laod() but not json.loads() because we are loading file as opposed to str this time
print(data)
# We can also print items to see the existing dictionary
print(data.items()) # It returns the dict as a touple inside list inside dict_item() function.

with open('jsonTimTutorial2.json','w') as f:
    json.dump(data,f)
    # This time it's just function calling and dumped the dict stored inside 'data' into the newly touched 'jsonTimTutorial2.json' file -> f.
    # This time dump instead of dumps as we are creating files as opposed to json dicts using json.dumps().