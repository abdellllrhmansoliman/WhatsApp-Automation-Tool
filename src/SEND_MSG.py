from typing import List


def send_whatsapp_message(is_locked: bool, number: str, message: str):
    """
    This function send msg to phone number in WhatsApp application to one student.
    :param number: phone number in WhatsApp will send msg to it
    :param message: the message to send
    :param is_locked: is it locked
    :return: None
    """
    if is_locked:
        return

    if  len(number) != 11:
        return

    if not message:
        return

    import pywhatkit as pk
    pk.sendwhatmsg_instantly(f"+2{number}", message, tab_close=True, wait_time=15)


def send_whatsapp_multi_messages(student_list: List):
    """
    This function send msg to phone number in WhatsApp application to all students.
    :param student_list: list of dict's each dict contains student info (name, parent_no, msg ....)
    :return: None
    """

    for student in student_list:
        if len(student["parent_number"]) != 11:
            continue

        if student["locked"]:
            continue

        if not student['message']:
            continue

        import pywhatkit as pk
        pk.sendwhatmsg_instantly(f"+2{student["parent_number"]}", student["message"], wait_time=15, tab_close=True,)
















