from .project import med_phone, med_email
from .menu_base import _normalize_key
class DoctorMenu:
    def menu_doctors(self):
        while True:
            print("\n--- LÉKAŘI (celkem %d) ---" % len(self.project.doctors))
            print("  [P] Přidat lékaře")
            print("  [V] Vypsat lékaře")
            print("  [U] Upravit lékaře")
            print("  [S] Smazat lékaře")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                self.add_doctor()
            elif choice in ("v", "w"):
                self.show_doctors()
            elif choice in ("u", "e"):
                self.edit_doctor()
            elif choice in ("s", "-", "d"):
                self.delete_doctor()
            elif choice in ("z", ""):
                return
            else:
                print("Neznámá volba.")
    def show_doctors(self):
        if not self.project.doctors:
            print("Zatím žádní lékaři. Přidej je přes L → P.")
            return
        print("\nLÉKAŘI (celkem %d):" % len(self.project.doctors))
        for i, d in enumerate(self.project.doctors, start=1):
            print("  %d) %s" % (i, d.name))
            print("     Telefon: %s | E-mail: %s" % (d.phone_text, d.email_text))
            print("     Kvalifikace: %s" % d.quals_text)
            print("     Dostupnost: %s" % d.availability_text())
    def add_doctor(self):
        first_name = self.read_line("Jméno (Enter = zrušit):")
        if not first_name:
            print("Zrušeno.")
            return
        last_name = self.read_line("Příjmení (Enter = zrušit):")
        if not last_name:
            print("Zrušeno.")
            return
        phone = self.ask_contact(
            "Telefon", med_phone,
            "Telefon (povinný, např. +420 777 123 456; Z = zrušit): ", disable_back=True)
        if phone is None:
            print("Zrušeno.")
            return
        email = self.ask_contact(
            "E-mail", med_email,
            "E-mail (povinný, např. adam@email.cz; Z = zrušit): ", disable_back=True)
        if email is None:
            print("Zrušeno.")
            return
        qualifications = self.ask_quals(
            "Čísla kvalifikací, které lékař má (např. 1,3; Enter = žádné; Z = zrušit): ",
            disable_back=True)
        if qualifications is None:
            print("Zrušeno.")
            return
        doctor = self.project.add_doctor(first_name, last_name, phone, email, qualifications)
        print("Přidán lékař č. %d: %s" % (len(self.project.doctors), doctor.name))
        print("  Telefon: %s | E-mail: %s" % (doctor.phone_text, doctor.email_text))
        print("  Kvalifikace: %s | Dostupnost: %s" % (doctor.quals_text, doctor.availability_text()))
        self.save()
        if self.ask("Nastavit dostupnost hned? (můžeš přepínat jednotlivé dny a směny) [A/n]:", True):
            self.edit_availability(doctor)
    def edit_doctor(self):
        doctor = self.pick_doctor("Kterého lékaře upravit")
        if doctor is None:
            return
        print("Aktuální údaje:")
        print("  Jméno a příjmení: %s" % doctor.name)
        print("  Telefon: %s | E-mail: %s" % (doctor.phone_text, doctor.email_text))
        print("  Kvalifikace: %s" % doctor.quals_text)
        print("  Dostupnost: %s" % doctor.availability_text())
        first_name = self.read_line("Nové jméno (Enter = ponechat):")
        last_name = self.read_line("Nové příjmení (Enter = ponechat):")
        phone = self.ask_contact(
            "Telefon", med_phone,
            "Nový telefon (Enter = ponechat): ", default_value=doctor.phone)
        email = self.ask_contact(
            "E-mail", med_email,
            "Nový e-mail (Enter = ponechat): ", default_value=doctor.email)
        print("Nynější kvalifikace: %s" % doctor.quals_text)
        qualifications = self.ask_quals(
            "Nové kvalifikace – čísla z katalogu (Enter = ponechat, '-' = smazat): ",
            default_value=list(doctor.qualifications))
        self.project.update_doctor(
            doctor.id, first_name=first_name or None, last_name=last_name or None,
            phone=phone, email=email, qualifications=qualifications,
        )
        print("Uloženo: %s | telefon: %s | e-mail: %s | kvalifikace: %s" % (
            doctor.name, doctor.phone_text, doctor.email_text, doctor.quals_text))
        self.save()
        if self.ask("Upravit dostupnost lékaře (jednotlivé dny a směny)? [A/n]:", True):
            self.edit_availability(doctor)
    def delete_doctor(self):
        doctor = self.pick_doctor("Kterého lékaře smazat")
        if doctor is None:
            return
        if not self.ask("Opravdu smazat lékaře %s? [a/N]: " % doctor.name, False):
            print("Nesmazáno.")
            return
        deleted = self.project.delete_doctor(doctor.id)
        print("Lékař smazán. Zároveň bylo smazáno pravidel, která na něj odkazovala: %d." % deleted)
        self.save()
