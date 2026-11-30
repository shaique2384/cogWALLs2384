from music21 import *
import random
# Linden Mayer Systems
# L Systems are incredibly versatile processesthat allows us to model a broad range of structures from natural phenomenons like plant growth and rootsystems to geomatric and fractal patterns in the realm of creative coding.
# They offer a way to generate interesting creative coding, they offer a way to generate interesting and complex patterns by rewriting a few simple rules.
def main():
    # Let's create a dictionary to establish the rules for our L systems and a list to serve as the axiom.
    # So far we have used context free lsystems, meaning production rules are applied independently to each symbol without considering any other symbols in the sequence
    # We might consider each symbol has its own identity unphased by its surroundings.
    
    my_rules={
        (('A',),'B',('C',)):['A','A','B'],
        (('A',),'A',('B',)):['B','C','D'],
        (('B',),'C',('D',)):['D','C','A','B']
    }
    # symbol as keys and the production rule generated symbols as values
    my_axiom=['A','B','C']

    # Generate an l-system with 10 iterations
    for i in range(13):

        # Update the axiom
        my_axiom=lindenmayer_translation(my_rules,my_axiom)
    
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

        # Iterate over the keys
            for key in rules: # This is same as iterating over rules.keys() wherease iterating over rules.values() would have returned values

                # Create contexts to the left and right of the current symbol
                left_context=axiom[i-len(key[0]):i] # len(key[0]) could be more than 1 i.e, (A,B,C),A: [B,C] 
                right_context=axiom[i+1:i+1+len(key[-1])] # because the slice is like range, excludes the upper bounds and we are generalizing for len(axiom) bigger than 3 so right_context can have index greater than 2

                # Check wheather the current symbol and its context match the key and execute reproduction
                if (tuple(left_context),symbol,tuple(right_context))==key: # We are plugging in what we have concatenated into our axiom by previous loops

                    # Rewrite the symbol as before
                    translation[i]=rules[key] # Populates in this iteration according to the context sensitive input rules

    # The transformed axiom is represented as a list of lists, but we will return a flattened version, python in built function sum() does that for us behind the curtains.
    # While normally used to add numbers sum() can also concatenate lists.
    # We will provide our nested list as the first argument and an empty list as the second argument
    return sum(translation,[])






if __name__=='__main__':
    main()