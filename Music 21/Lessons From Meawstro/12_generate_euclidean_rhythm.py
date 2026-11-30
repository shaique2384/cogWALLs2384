from music21 import *


us = environment.UserSettings()
p = "/home/shaique2384/App Image/MuseScore-Studio-4.7.7.261109195-x86_64.AppImage"
us["musicxmlPath"] = p
us["musescoreDirectPNGPath"] = p
print("musicxmlPath:", us["musicxmlPath"])
print("musescoreDirectPNGPath:", us["musescoreDirectPNGPath"])
'''
    # We will explore the intersection with number theory and music
    # Reference: Toussaint, G. The Euclidean Algorythm Generates Trditional Musical Rhythms.
    # The Euclidean algorythm computes HCF of two given integers
    # Imagin we have two sound onsets of attack X, X that we want to distribute evenly as possible across 5 units of time we will call timesteps.
    # We can visual this with grid of size=(1,5) where each subsequent column represents the time steps
    # Since 5 can not be perfectly divided by 2 the distribution that comes closest to being even results being a pattern 3 followed by a 2
    # Similarly with 3 onsets across seven timesteps, a perfect division is impossible the closest we can get to an even distribution yields a rhythm of 2 plus 3 plus 2.
    # When timesteps are all divisible by a given number of onsets, such as 4 onsets across eight time steps, it is reasonable to assume that an Euclidean rhythm could be expressed as equally spaced pulses.
    # Euclidean rhythms however are considered cyclica; results to a single onset across two time steps which is repeated four times.
    # Let's consider how we can calculate an Euclidean rhythm for any given number of onsets and time steps, taking the example of 5 onsets across 13 time steps.
    # First we need to determine how many time steps to allocate to each onset.
    # If we divide 13 timesteps divided by 5 onsets, we get a base value of two with a remainder of three, (13.0/5):.0f steps with a remainder of 13.0%5.
    # Each onset will receive a minimum of two timesteps and three onsets will receive an extra time step. [Note that 4 onset of three ts will result in minimum ts of 1 which is not desired]
    # So we have 3,3,3,2,2
    # Now we'll determine how to arrange these to achieve the closest to even distribution.
    # We will take each group in turn and compare it to the last group in the sequence.
    # If they are different, we'll move the last group and append it to the end of the current group, thereby creating a new group with a [3,2],3,3,2 pattern.
    # After iterating through the sequence [3,2],[3,2],3 we'll circle back to the first group and repeat the process of comparing each group in turn to the last group.
    # If they differ we'll append the last group to the end of the current group [3,2,3],[3,2]
    # This process continues until the first and last groups are identical or until the entire sequence consolidates into a single group.
    # Our final pattern reflecting the even most distribution of five onsets across 13 steps is a sequence of [3,2,3,3,2]
'''

def main():
    # Let's unleash music21
    my_rhythm=[(euclidean_rhythm(11,15,i+1)) for i in range(len(euclidean_rhythm(11,15))-1)]
    for i in range(len(my_rhythm)):
        my_rhythm[0]+=my_rhythm[i]
    my_rhythm=my_rhythm[0]
    print(my_rhythm)
    euclidean_stream=stream.Stream([note.Note(duration=duration.Duration(0.25*i)) for i in my_rhythm])
    euclidean_stream.insert(0,meter.TimeSignature('15/16'))
    euclidean_stream.show()
    '''
    print(euclidean_rhythm(5,13))
    # We got this, [3, 2, 3, 3, 2], pa ah pa pa ah pa ah pa
    # if we create a least with args 4,8 will create a list of single value 2
    print(euclidean_rhythm(4,8))
    # it is reduced to two because 4 onsets on 8 time steps is a simple 4 time repetition, so our function returns the dna rhythm
    print(euclidean_rhythm(4,10))
    # The even ost distribution of four onsets across 10 time steps is a 3-2-3-2 so it prints [3,2]
    '''

def euclidean_rhythm(onsets:int,timesteps:int,rotation:int=0)->list:
    '''
    Generate a Euclidean Rhythm and implements Rhythm Necklace. Rhythm necklace represents a rhyhtm visually, with time steps arranged around a circle akin to a necklace. It basically rearranges the list of durations where rhythm[o] and nested sequence transposes clockwise or anti clockwise.
    '''

    # Calculate the base number of timesteps per onset
    minTS=timesteps//onsets

    # Calculate the number of onsets to receive an extra time step
    remainderTS=timesteps%onsets

    # Distribute the timesteps amongst the onsets to create duration
    rhythm=[[minTS+1] if i<remainderTS else [minTS] for i in range(onsets)]
    '''
    rhythm=[]
    for i in range(onsets):
        if i<remainderTS:
            rhythm.append([minTS+1])
            # can be 1 or can be minimum delta
        else:
            rhythm.append([minTS])
    # To arange the contents of list rhythm as evenly as possible we'll iterate until the first element of rhythm is equal to the final element
    print(rhythm)
    '''

  # Loop infinitly untill first and last groups are the same
    while rhythm[0]!=rhythm[-1]:
        # For loop population
        for curr_group in rhythm:

            # Check wheather the current group is the same as the final one
            if curr_group!=rhythm[-1]:

                # Move the last i to the end of the current group
                curr_group+=rhythm.pop(-1)
                '''
                # The Python list.pop() method removes and returns an item from a list. It modifies the previous curr_group in place meaning it doesn't have that rhythm[i][-1] memeber.
                # and then cat-assign that rhythm[i][-1] memeber.
                # Our function now generates a Euclidian rhythm based on user provided arguments.
                # Cases producing a single euclidean rhythm, such as the previous example of our four onsets across 13 time steps will now create a single nested list within rhythm | cases that result in the repetition of a shorter Euclidean rhythm, such as four onsets across eight time steps, will create a list of lists, each subsequent list being a repetition of the first.
                # Therefore after completing the loop, we will retrieve the euclidean rhythm by accessing the zero index of rhythm before returning it
                '''

    # Retrieve the Euclidean rhythm, we don't need
    rhythm=rhythm[0]

    # Calculate the rotation value modulo onsets
    rotation%=len(rhythm)
    # This way we can specify any rotation int and modulo operator will always produce a value between zero and length of the list | If we provide a value of rotation that exceeds the length of rhythm, it will simply correspond to more than one rotation around the circle.
    
    # Rotate the rhythm to start from the index of the next attack
    rhythm=rhythm[rotation:]+rhythm[:rotation]
    # See how powerful python is? haha lol, super modular, modular modes? we can go beyond with .cyclicscale() s
    
    return rhythm

if __name__=='__main__':
    main()