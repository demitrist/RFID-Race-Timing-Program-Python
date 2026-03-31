"""
UI Dialogs module
"""

# Import dialogs individually to avoid circular dependencies
# from .edit_race_dialog import EditRaceDialog
# from .edit_participant_dialog import EditParticipantDialog
from .manage_finish_times_dialog import ManageFinishTimesDialog

__all__ = ['ManageFinishTimesDialog']
