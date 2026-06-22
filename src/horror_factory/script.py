from __future__ import annotations

from .models import NarratorProfile, StoryBrief


def draft_script(brief: StoryBrief, narrator: NarratorProfile) -> str:
    """Create a strong local draft that can later be replaced by an LLM call."""
    target_words = max(450, brief.duration_minutes * 125)
    beats = [
        f"Main hoon {narrator.name}, aur aaj ki kahani hai {brief.topic}.",
        "Raat ka waqt tha. Registan ki hawa mein mitti ke saath kuch purani fusahat bhi ghoom rahi thi.",
        "Gaon ke log kehte the ki purani haveli ke andar do parchhaiyan rehti hain, dono ek dusre jaisi, lekin niyat alag.",
        "Pehli dayan chup rehti thi. Dusri hasti thi. Aur jis raat dono ek saath dikh jaati, subah koi na koi gayab milta.",
        "Kahani ki shuruat ek musafir se hoti hai, jo baarish se bachne ke liye us haveli ke darwaze tak pahunch gaya.",
        "Darwaza khud khula. Andar ek diya jal raha tha, jaise kisi ne uska intezar kiya ho.",
        "Usne ek awaaz suni: 'Der kar di tumne.'",
        "Musafir ne mudkar dekha, lekin peeche sirf deewar thi. Phir bhi us deewar par do auraton ki parchaiyan hil rahi thi.",
        "Jaise-jaise raat badhti gayi, haveli apni sachchai kholti gayi: dono dayan kabhi behne thi.",
        "Unhe dhokha diya gaya, zinda deewar mein chunwa diya gaya, aur unki aakhri saans ek shraap ban gayi.",
        "Lekin sabse bhayanak baat yeh thi ki shraap har ajnabi par nahi lagta tha. Sirf un par lagta tha jo jhoot lekar aate the.",
        "Musafir bhi ek raaz chhupa raha tha. Uske bag mein wahi purani chandi ki payal thi jo kabhi un dono behno ki thi.",
        "Haveli ki deewarein saans lene lagi. Diya bujh gaya. Aur andhere mein kisi ne uske kaan ke paas kaha: 'Ab sach bol.'",
        "Subah gaon walon ko haveli ke bahar sirf ek bag mila. Uske andar payal nahi thi. Bas do nayi laal chudiyan thi.",
        "Aaj bhi Rajasthan ke us raste par raat ko agar payal ki awaaz aaye, toh jawab mat dena.",
        "Kyunki kabhi-kabhi kahani sunane wala bhi kahani ka hissa ban jaata hai.",
    ]
    expansions = [
        "Hawa phir tez hui. Ret ke zarre khidkiyon se takraane lage, aur har takrahat mein ek naam sunai deta tha.",
        "Haveli ke aangan mein latakta purana jhoola dheere-dheere hilne laga, bina kisi haath ke.",
        "Musafir ko laga jaise upar ki manzil se koi uski chaal gin raha ho: ek, do, teen.",
        "Diye ki lau kabhi lambi hoti, kabhi neeli, aur har baar deewar par ek naya chehra ban jaata.",
        "Usne apni jeb se taweez nikala, lekin dhaaga apne aap toot kar zameen par gir gaya.",
        "Door mandir ki ghanti baji, par gaon mein us raat koi pooja nahi ho rahi thi.",
        "Ek aurat ki halki si hansi aayi, phir dusri ki rone ki awaaz, dono ek hi saans mein.",
        "Jab usne payal ko chhua, thandi dhadkan uski ungliyon tak chadh gayi.",
        "Andar se kisi ne kaha, 'Sach bolne se jaan bach sakti hai, lekin jhoot se rooh bhi nahi bachegi.'",
        "Subah ki pehli roshni ne haveli ko chhua, toh deewar par bas do geeli hatheliyon ke nishaan bache the.",
    ]
    script_parts = [*beats]
    index = 0
    while len("\n\n".join(script_parts).split()) < target_words:
        script_parts.append(expansions[index % len(expansions)])
        index += 1
    script = "\n\n".join(script_parts)
    return script
