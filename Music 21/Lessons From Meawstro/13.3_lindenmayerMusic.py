from music21 import *

def main():
    # Production rules
    my_rules={
        'A':'BXEGC',
        'B':'AEYGFD',
        'C':'AFGEGZBEGC',
        'DG':'BGYDEG'
    }
    '''ALSO ADD SCOPES FOR CHROMATICISM'''
    embd_rules={
        'A':'AB',
        'B':'A',
        'C':'BC',

        'D':'E',
        'E':'DF',
        'F':'EF',
        
        'X':'ABCAYG',
        'Y':'DEYXG'
    }
    '''
    AS RULES WE COULD ADD PARAMETERS TO OTHER FEARURES LIKE HARMONY,DYNAMICS,INSTRUMENTATION OR TIMBRE
    '''
    '''WE COULD EVEN USE L SYSTEMS TO MANIPULATE MOTIFS WHERE EACH CHARACTER REPRESENTS A TRANSFORMATION'''
    motif_rules={
        'A':'TRANSPOSE',
        'B':'RETROGRADE',
        'C':'INVERT',
        'D':'AUGMENT'
    }
    '''WE COULD GENERATE MULTIPLE VOICES IN A COMPOSITION FROM SINGLE L SYSTEM ASSIGNING DIFFERENT CHARACTERS TO DIFFERENT VOICES'''
    '''INSTEAD OF MAPPING A CHARACTER TO JUST ONE ELEMENT WE COULD USE STOCHASTIC APROACH WHERE EACH CHARACTER IS MAPPED TO MULTIPLE ELEMENTS EACH WITH IT'S OWN PROBABILITY OF BEING SELECTED; HENCE A STUDY IN DICTIONARIES'''


    # Note that E is never gets rewritten in successive iterations because no key forr E
    # let's map each character to a pitch names
    pitch_map={'A':'A3','B':'B3','C':'C4','D':'D4','E':'E4','F':'F4','G':'G4'}
    # Map each character s to intervals
    interval_map={'A':1,'B':2,'C':3,'D':4,'E':5,'F':6}
    # We will use the character G control the reverse the interval direction
    # Initialize the interval direction as ascending
    interval_direction=1
    # Initialize the pitch
    curr_pitch=pitch.Pitch('A4')

    # Let's create a duration map, will be helpful for using if conditionals
    #duration_map={'X':0.25,'Y':0.5,'Z':0.75}
    duration_map={'X':0.25,'Y':0.5,'Z':0.75}
    # Inititalize a note duration
    curr_duration=duration.Duration(0.125)

    ls_stream=stream.Stream()

    # Loop over each symbol in the lsystem sequence
    #for symbol in lindenmayer_system('A',my_rules,8):
    for symbol in lindenmayer_system('A',my_rules,8):

        # Append a note based on the mapping
        #ls_stream.append(note.Note(pitch_map[symbol],duration=duration.Duration(0.125)))
        # Check wheather the symbol is mapped to a duration
        if symbol in duration_map:
            curr_duration=duration.Duration(duration_map[symbol]/2)
        elif symbol=='G':
            interval_direction*=-1
        else: 
            # Don't worry, note is being created for both direction plus we are dealing with individual symbols inside the char list of symbol[i]s, the duration_map symbols are just flags that change the value of curr_direction in the current iteration
            #ls_stream.append(note.Note(pitch_map[symbol],duration=curr_duration))
            # This time we transpose
            curr_pitch=curr_pitch.transpose(interval_map[symbol]*interval_direction)
            # let's plug in the pitch and duration objects into the note object
            curr_note=note.Note(curr_pitch,duration=curr_duration)
            ls_stream.append(curr_note)
        '''
        AN ENDLESSLY TWISTING MELODY THAT CONTINUALLY MEANDERS FROM LOW TO HIGH AND BACK AGAIN
        '''
        '''
        THE OVERALL DRAMATIC SHAPE IS QUIET UNIFORM THROUGHOUT THE GENERATION, BECAUSE OF THE NATURE OF THE PLANT LEAVES
        '''
        '''
        IT'S ALSO WORTH NOTING THAT WE CAN EMBED THESE STRUCTURE DIRECTLY INTO THE 'RULES' OF OUR L SYSTEM
        '''
    ls_stream.show()
    # It's like arpeggiation, some kind of minimalist background texture to house something much more complex 

    # Print the results of the L-System
    #print(lindenmayer_system('A',my_rules,10))
    # We will use the print function to see how an initial axiom of the single character A is transformed after 10 iterations depending on the complexities of my_rules


def lindenmayer_system(axiom:str,rules:dict,iterations:int):
    '''
    Generate a string using Lindenmayer system
    '''

    for _ in range(iterations):

        # Apply rules to each symbol in the current string
        translation=[rules.get(symbol,symbol) for symbol in axiom] # Returns the value of a key if the key is in the dictionary rules else fallback value as itself!
        # .get() method allows us to check wheather the input symbol exists as a key in the dictionary
        # It takes two arguments; the symbol we are checking and the fallback value if no rule is defined. We specify the fallback value as the symbol itself meaning the symbol remains as aconstant without involving into the reproduction process of the system

        # Update axiom
        axiom=''.join(translation)
        # We have now overwritten the original axiom with the newly translated sequence ready for the next iteration or final output 
        
    # when all iterations have been performed we can return the axiom variable which now contains the final output of the lsystem
    return axiom
    # We will test it in the main() function which we'll call at the bottom of our script/

if __name__=='__main__':
    main()

