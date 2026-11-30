from music21 import *
import random
# Linden Mayer Systems
# L Systems are incredibly versatile processesthat allows us to model a broad range of structures from natural phenomenons like plant growth and rootsystems to geomatric and fractal patterns in the realm of creative coding.
# They offer a way to generate interesting creative coding, they offer a way to generate interesting and complex patterns by rewriting a few simple rules.
def main():
    # Let's create a dictionary to establish the rules for our L systems and a list to serve as the axiom.

    my_rules0={
        'A':['B','C'],
        'B':['C'],
        'C':['A']
    }
    # symbol as keys and the production rule generated symbols as values
    
    my_rules1={
        'A':['C'],
        'B':['A','C'],
        'C':['B']
    }

    table_ls=[my_rules0,my_rules1]
    # So far we have used context free lsystems, meaning production rules are applied independently to each symbol without considering any other symbols in the sequence
    # We might consider each symbol has its own identity unphased by its surroundings.
    my_axiom=['A']

    # Generate an l-system with 10 iterations
    for i in range(10):

        # Update the axiom
        my_axiom=lindenmayer_translation(random.choice(table_ls),my_axiom)
    
    print(my_axiom)
    # Don't worry, different population for random and my_rules can cancel each other out partially

def lindenmayer_translation(rules:dict,axiom:list):
    '''
    Rewrite the symbols within the axiom according to the rules
    '''

    # Created a nested list containing each symbol within the axiom
    translation=[[symbol] for symbol in axiom] # column space out of a row

    # Subsequently our function will rewrite only those symbols that appear in the rules.
    # This approach ensures any symbol in the axiom that do not appear in the rules remain constant

    # Iterate over the axiom
    for i,symbol in enumerate(axiom):

        # Check wheather there is a rule for the symbol
        if symbol in rules.keys(): 
            # dict.keys() Return a set-like object providing a view on the dict's keys.
            # If the rule exists we can rewrite the symbol at the correct index of translation

            # Rewrite the symbol
            translation[i]=rules[symbol] # Returns the value of the dict argument for key=symbol
            # We obtain the correct transformation by keying the rules dictionary with the current symbol
    
    # The transformed axiom is represented as a list of lists, but we will return a flattened version, python in built function sum() does that for us behind the curtains.
    # While normally used to add numbers sum() can also concatenate lists.
    # We will provide our nested list as the first argument and an empty list as the second argument
    return sum(translation,[])






if __name__=='__main__':
    main()